// Team performance: per-surveyor counts, targets, quality and field time, ranked by the server.
// The page only displays what GET /v1/team/performance returns; it computes nothing itself.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { type Page } from '../../lib/api'
import { useAT } from '../../i18n/admin'
import { fmtTime, qs, useGet } from '../../components/admin/hooks'
import { Badge, Empty, ErrorBox, Loading } from '../../components/admin/ui'
import type { Project } from '../../components/admin/types'

type Row = {
  rank: number
  surveyor: { id: string; full_name: string; username: string; status: string }
  surveys_today: number; surveys_week: number; surveys_total: number; valid_total: number
  flagged: number; rejected: number
  today_target_pct: number | null; week_target_pct: number | null
  total_target: number | null; total_target_pct: number | null
  days_worked: number; hours_in_field: number; avg_surveys_per_day: number | null
  first_check_in_at: string | null; last_check_in_at: string | null; checked_in_today_at: string | null
}
type Perf = { today: string; week_start: string; targets: { daily: number | null; weekly: number | null }; ranking_rule: string; items: Row[] }

const pctTone = (p: number | null) => (p === null ? undefined : p >= 100 ? 'ok' : p >= 60 ? 'warn' : 'bad')
const Pct = ({ p }: { p: number | null }) => (p === null ? null : <Badge tone={pctTone(p)}>{p}%</Badge>)
const fmtDate = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString() : '—')
const fmtClock = (iso: string | null) => (iso ? new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—')

export default function Team() {
  const t = useAT()
  const projects = useGet<Page<Project>>('/projects?limit=200')
  const [f, setF] = useState({ from: '', to: '', project_id: '' })
  const [query, setQuery] = useState(f)
  const perf = useGet<Perf>(`/team/performance${qs(query)}`)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const d = perf.data

  return (
    <>
      <div className="row"><h2 style={{ margin: 0 }}>{t('team')}</h2><button className="secondary small" onClick={perf.reload}>{t('refresh')}</button></div>
      <form className="row" onSubmit={(e) => { e.preventDefault(); setQuery(f) }}>
        <label>{t('project')}<select value={f.project_id} onChange={set('project_id')}>
          <option value="">{t('all')}</option>{(projects.data?.items ?? []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select></label>
        <label>{t('from')}<input type="date" value={f.from} onChange={set('from')} /></label>
        <label>{t('to')}<input type="date" value={f.to} onChange={set('to')} /></label>
        <button type="submit">{t('apply')}</button>
        {(query.from || query.to || query.project_id) && <button type="button" className="secondary" onClick={() => { const e = { from: '', to: '', project_id: '' }; setF(e); setQuery(e) }}>{t('all_time')}</button>}
      </form>
      <ErrorBox error={perf.error} />
      <Loading on={perf.loading && !d} />
      {d && (
        <>
          <p className="muted">
            {t('period')}: {query.from || query.to ? `${query.from || '…'} → ${query.to || '…'}` : t('all_time')}.{' '}
            {t('targets')}: {d.targets.daily ?? '—'} {t('per_day')}, {d.targets.weekly ?? '—'} {t('per_week')}
            {!d.targets.daily && !d.targets.weekly && <> ({t('targets_hint')} <Link to="/admin/settings">{t('settings')}</Link>)</>}.{' '}
            {t('ranking')}: {d.ranking_rule}
          </p>
          <div className="card table-wrap">
            <table className="team">
              <thead>
                <tr>
                  <th>#</th><th>{t('surveyor')}</th>
                  <th>{t('today')}</th><th>{t('this_week')}</th><th>{t('total')}</th>
                  <th>{t('valid_surveys')}</th><th>{t('flagged')}</th><th>{t('rejected')}</th>
                  <th>{t('days_worked')}</th><th>{t('hours_in_field')}</th><th>{t('avg_per_day')}</th>
                  <th>{t('first_check_in')}</th><th>{t('last_check_in')}</th><th>{t('in_today')}</th>
                </tr>
              </thead>
              <tbody>
                {d.items.map((r) => (
                  <tr key={r.surveyor.id} className={r.surveyor.status !== 'active' ? 'dim' : ''}>
                    <td><b>{r.rank}</b></td>
                    <td>{r.surveyor.full_name}<div className="muted">{r.surveyor.username}{r.surveyor.status !== 'active' && ` · ${r.surveyor.status}`}</div></td>
                    <td>{r.surveys_today} <Pct p={r.today_target_pct} /></td>
                    <td>{r.surveys_week} <Pct p={r.week_target_pct} /></td>
                    <td>{r.surveys_total}{r.total_target !== null && <span className="muted"> / {r.total_target}</span>} <Pct p={r.total_target_pct} /></td>
                    <td><b>{r.valid_total}</b></td>
                    <td>{r.flagged > 0 ? <Badge tone="warn">{r.flagged}</Badge> : 0}</td>
                    <td>{r.rejected > 0 ? <Badge tone="bad">{r.rejected}</Badge> : 0}</td>
                    <td>{r.days_worked}</td>
                    <td>{r.hours_in_field}</td>
                    <td>{r.avg_surveys_per_day ?? '—'}</td>
                    <td title={fmtTime(r.first_check_in_at)}>{fmtDate(r.first_check_in_at)}</td>
                    <td title={fmtTime(r.last_check_in_at)}>{fmtDate(r.last_check_in_at)} {fmtClock(r.last_check_in_at)}</td>
                    <td>{r.checked_in_today_at ? fmtClock(r.checked_in_today_at) : <span className="muted">{t('not_in')}</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Empty show={d.items.length === 0} />
          </div>
          <p className="muted">{t('team_notes')}</p>
        </>
      )}
    </>
  )
}
