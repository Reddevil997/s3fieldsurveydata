import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Page } from '../../lib/api'
import { enqueue, newId } from '../../lib/outbox'
import { currentFix, latestFix, onFix, recordPoint, startTracking, type Fix } from '../../lib/location'
import { cachedGet, useCached, type ClientConfig, type Project, type WorkDay } from '../../components/surveyor/cache'
import { useOutbox } from '../../components/surveyor/useOutbox'
import { fmtTime, useST } from '../../components/surveyor/strings'

// What this device last did about the work day; shown until the server's record is available.
type LocalDay = { client_id: string; checked_in_at: string; checkout_client_id?: string; checked_out_at?: string }
const DAY_KEY = 'fs.workday'
const readLocalDay = (): LocalDay | null => { try { return JSON.parse(localStorage.getItem(DAY_KEY) || 'null') } catch { return null } }
const writeLocalDay = (d: LocalDay | null) => (d ? localStorage.setItem(DAY_KEY, JSON.stringify(d)) : localStorage.removeItem(DAY_KEY))
const sameDay = (iso: string) => new Date(iso).toDateString() === new Date().toDateString()

function useFix() {
  const [fix, setFix] = useState<Fix | null>(latestFix())
  useEffect(() => onFix(setFix), [])
  return fix
}

export default function Today({ config }: { config?: ClientConfig }) {
  const t = useST()
  const outbox = useOutbox()
  const fix = useFix()
  const [server, setServer] = useState<WorkDay | null | undefined>(undefined) // undefined = unknown (offline)
  const [local, setLocal] = useState<LocalDay | null>(readLocalDay)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const projects = useCached<Page<Project>>('/projects')

  const loadDay = async () => {
    const r = await cachedGet<WorkDay>('/workdays/current')
    if (r.error?.status === 404) setServer(null)
    else if (!r.stale && r.data) setServer(r.data)
    else setServer(undefined)
  }
  useEffect(() => { void loadDay() }, [outbox.lastSync])

  // Keep the questionnaires of assigned projects on the device for offline surveys.
  useEffect(() => {
    if (projects.stale || !projects.data) return
    for (const p of projects.data.items) void cachedGet(`/projects/${p.id}/active-questionnaire`)
  }, [projects.data, projects.stale])

  const pendingIds = new Set(outbox.items.filter((i) => i.status === 'pending').map((i) => i.client_id))
  const localIn = local && sameDay(local.checked_in_at) ? local : null
  // Server record wins; the local record covers what is still waiting to sync.
  const checkedInAt = server?.checked_in_at ?? (localIn && (server === undefined || pendingIds.has(localIn.client_id)) ? localIn.checked_in_at : null)
  const checkedOutAt = server?.checked_out_at ?? (localIn?.checked_out_at && (server === undefined || server === null || pendingIds.has(localIn.checkout_client_id ?? '')) ? localIn.checked_out_at : null)
  const dayOpen = !!checkedInAt && !checkedOutAt && !(server && server.checked_out_at)

  const locError = (e: unknown) => {
    const msg = e instanceof Error ? e.message.toLowerCase() : ''
    return msg.includes('denied') || msg.includes('permission') ? t('location_denied') : t('location_unavailable')
  }

  const startDay = async () => {
    setErr(''); setBusy(true)
    try {
      const f = await currentFix()
      const client_id = newId()
      const at = new Date().toISOString()
      await enqueue('work_day.check_in', '/workdays/check-in', { client_id, at, location: { lat: f.lat, lng: f.lng, accuracy_m: f.accuracy_m } }, { client_id })
      await recordPoint('check_in', f)
      const d = { client_id, checked_in_at: at }
      writeLocalDay(d); setLocal(d)
      if (config) startTracking(config.location_interval_seconds)
    } catch (e) { setErr(locError(e)) } finally { setBusy(false) }
  }

  const endDay = async () => {
    if (!confirm(t('confirm_end_day'))) return
    setErr(''); setBusy(true)
    try {
      let f: Fix | null = null
      try { f = await currentFix(10000) } catch { f = latestFix() }
      const client_id = newId()
      const at = new Date().toISOString()
      await enqueue('work_day.check_out', '/workdays/check-out', { client_id, at, ...(f ? { location: { lat: f.lat, lng: f.lng, accuracy_m: f.accuracy_m } } : {}) }, { client_id })
      if (f) await recordPoint('check_out', f)
      const d = { ...(local ?? { client_id: '', checked_in_at: checkedInAt ?? at }), checkout_client_id: client_id, checked_out_at: at }
      writeLocalDay(d); setLocal(d)
    } finally { setBusy(false) }
  }

  return (
    <>
      <section className="card">
        <h2>{t('today')}</h2>
        {checkedInAt ? (
          <p>{t('checked_in_at')}: <b>{fmtTime(checkedInAt)}</b>{checkedOutAt && <><br />{t('checked_out_at')}: <b>{fmtTime(checkedOutAt)}</b></>}</p>
        ) : (
          <><p>{t('not_checked_in')}</p><p className="muted">{t('start_day_hint')}</p></>
        )}
        <p className="muted">
          {fix ? <>{t('location_ok')} · {t('accuracy')} {fix.accuracy_m} m · {fmtTime(fix.at)}</> : t('location_off')}
        </p>
        {err && <p className="error">{err}</p>}
        {busy && <p>{t('getting_location')}</p>}
        <div className="row">
          {!dayOpen && <button disabled={busy} onClick={startDay}>{t('start_day')}</button>}
          {dayOpen && <button className="secondary" disabled={busy} onClick={endDay}>{t('end_day')}</button>}
        </div>
      </section>

      <section className="card">
        <h2>{t('projects')}</h2>
        {projects.stale && projects.data && <p className="muted">{t('offline_copy')}</p>}
        {projects.data && projects.data.items.length === 0 && <p>{t('no_projects')}</p>}
        <ul className="list">
          {projects.data?.items.map((p) => (
            <li key={p.id}>
              <div>
                <b>{p.name}</b>
                {p.brief && <p className="muted clamp">{p.brief}</p>}
                {!!p.target_count && <span className="muted">{t('target')}: {p.target_count}</span>}
              </div>
              <Link className="button" to={`/field/projects/${p.id}/survey`}>{t('start_survey')}</Link>
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}
