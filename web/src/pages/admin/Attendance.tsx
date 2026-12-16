// Daily attendance log (check-in/out time, place, hours) with per-surveyor totals and an export
// for stipend and attendance records. All values come from the server.
import { useState } from 'react'
import { api, type Page } from '../../lib/api'
import { useSession } from '../../lib/session'
import { useAT } from '../../i18n/admin'
import { openFile, qs, useAction, useGet } from '../../components/admin/hooks'
import { Badge, Empty, ErrorBox, Loading } from '../../components/admin/ui'
import type { User } from '../../components/admin/types'

type P = { lat: number; lng: number } | null
type Row = {
  id: string; day: string; surveyor: { id: string; full_name: string; username: string }
  checked_in_at: string; check_in_location: P; checked_out_at: string | null; check_out_location: P
  auto_closed: boolean; status: 'in_field' | 'checked_out' | 'auto_closed'; hours: number; surveys: number
}
type Summary = { surveyor: { id: string; full_name: string; username: string }; days_present: number; total_hours: number; average_hours_per_day: number; days_not_checked_out: number; surveys: number }
type Att = { from: string; to: string; items: Row[]; summary: Summary[] }

const clock = (iso: string | null) => (iso ? new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—')
const Place = ({ p }: { p: P }) => (p
  ? <a href={`https://maps.google.com/?q=${p.lat},${p.lng}`} target="_blank" rel="noopener noreferrer">{p.lat.toFixed(4)}, {p.lng.toFixed(4)}</a>
  : <span className="muted">—</span>)

export default function Attendance() {
  const t = useAT()
  const { can } = useSession()
  const surveyors = useGet<Page<User>>('/users?role=surveyor&limit=200')
  const [f, setF] = useState({ from: '', to: '', surveyor_id: '' })
  const [query, setQuery] = useState(f)
  const att = useGet<Att>(`/attendance${qs(query)}`)
  const act = useAction()
  const [files, setFiles] = useState<{ file_id: string; filename: string; rows: number }[]>([])
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const d = att.data

  const exportAs = async (format: 'xlsx' | 'csv') => {
    if (!d) return
    const r = await act.run(() => api<{ file_id: string; filename: string; rows: number }>('/attendance/export', {
      method: 'POST', json: { from: d.from, to: d.to, surveyor_id: query.surveyor_id || null, format },
    }))
    if (r) { setFiles((x) => [r.value, ...x]); await act.run(() => openFile(r.value.file_id)) }
  }

  return (
    <>
      <div className="row"><h2 style={{ margin: 0 }}>{t('attendance')}</h2><button className="secondary small" onClick={att.reload}>{t('refresh')}</button></div>
      <form className="row" onSubmit={(e) => { e.preventDefault(); setQuery(f) }}>
        <label>{t('surveyor')}<select value={f.surveyor_id} onChange={set('surveyor_id')}>
          <option value="">{t('all')}</option>{(surveyors.data?.items ?? []).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
        </select></label>
        <label>{t('from')}<input type="date" value={f.from} onChange={set('from')} /></label>
        <label>{t('to')}<input type="date" value={f.to} onChange={set('to')} /></label>
        <button type="submit">{t('apply')}</button>
        {can('exports.create') && d && (
          <>
            <button type="button" className="secondary" disabled={act.busy} onClick={() => exportAs('xlsx')}>{t('export_excel')}</button>
            <button type="button" className="secondary" disabled={act.busy} onClick={() => exportAs('csv')}>{t('export_csv')}</button>
          </>
        )}
      </form>
      <ErrorBox error={att.error || act.error} />
      {files.length > 0 && <p className="muted">{files.map((x) => (
        <span key={x.file_id}><button className="small secondary" onClick={() => act.run(() => openFile(x.file_id))}>{t('download')}</button> {x.filename} · {x.rows} {t('rows')} </span>
      ))}</p>}
      <Loading on={att.loading && !d} />
      {d && (
        <>
          <p className="muted">{d.from} → {d.to}. {t('attendance_hint')}</p>
          <div className="card table-wrap">
            <h3>{t('summary')}</h3>
            <table>
              <thead><tr><th>{t('surveyor')}</th><th>{t('days_present')}</th><th>{t('total_hours')}</th><th>{t('avg_hours')}</th><th>{t('not_checked_out')}</th><th>{t('surveys')}</th></tr></thead>
              <tbody>{d.summary.map((s) => (
                <tr key={s.surveyor.id}><td>{s.surveyor.full_name}</td><td><b>{s.days_present}</b></td><td>{s.total_hours}</td><td>{s.average_hours_per_day}</td>
                  <td>{s.days_not_checked_out > 0 ? <Badge tone="warn">{s.days_not_checked_out}</Badge> : 0}</td><td>{s.surveys}</td></tr>
              ))}</tbody>
            </table>
            <Empty show={d.summary.length === 0} />
          </div>
          <div className="card table-wrap">
            <h3>{t('daily_log')}</h3>
            <table>
              <thead><tr><th>{t('date')}</th><th>{t('surveyor')}</th><th>{t('check_in')}</th><th>{t('place')}</th><th>{t('check_out')}</th><th>{t('place')}</th><th>{t('hours')}</th><th>{t('status')}</th><th>{t('surveys')}</th></tr></thead>
              <tbody>{d.items.map((r) => (
                <tr key={r.id}>
                  <td>{r.day}</td><td>{r.surveyor.full_name}</td>
                  <td>{clock(r.checked_in_at)}</td><td><Place p={r.check_in_location} /></td>
                  <td>{clock(r.checked_out_at)}</td><td><Place p={r.check_out_location} /></td>
                  <td>{r.hours}</td>
                  <td>{r.status === 'in_field' ? <Badge tone="ok">{t('in_field')}</Badge> : r.status === 'auto_closed' ? <Badge tone="warn">{t('auto_closed')}</Badge> : t('checked_out')}</td>
                  <td>{r.surveys}</td>
                </tr>
              ))}</tbody>
            </table>
            <Empty show={d.items.length === 0} />
          </div>
        </>
      )}
    </>
  )
}
