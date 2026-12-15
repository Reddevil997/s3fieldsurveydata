// Surveyor locations: live positions, a day's trail with survey pins, and coverage.
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { CircleMarker, GeoJSON, MapContainer, Polyline, Popup, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import type { FeatureCollection } from 'geojson'
import { Link } from 'react-router-dom'
import { api, type Page } from '../../lib/api'
import { useAT } from '../../i18n/admin'
import { fmtTime, qs, useGet } from '../../components/admin/hooks'
import { Badge, ErrorBox } from '../../components/admin/ui'
import type { ClientConfig, History, LivePosition, Project, User } from '../../components/admin/types'

// Initial view before any data arrives (Hyderabad); the map then fits to the data shown.
const START: [number, number] = [17.385, 78.4867]
// Days are the business day in the server's configured time zone.
const today = (timeZone?: string) => new Date().toLocaleDateString('en-CA', timeZone ? { timeZone } : {})

function FitTo({ points }: { points: [number, number][] }) {
  const map = useMap()
  useEffect(() => {
    if (points.length === 1) map.setView(points[0], 15)
    else if (points.length > 1) map.fitBounds(L.latLngBounds(points), { padding: [30, 30] })
  }, [points, map])
  return null
}

function BaseMap({ children, fit }: { children: ReactNode; fit: [number, number][] }) {
  return (
    <div className="mapbox">
      <MapContainer center={START} zoom={12} style={{ height: '100%', width: '100%' }}>
        <TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        {children}
        <FitTo points={fit} />
      </MapContainer>
    </div>
  )
}

export default function MapPage() {
  const t = useAT()
  const [tab, setTab] = useState<'live' | 'history' | 'coverage'>('live')
  return (
    <>
      <div className="row">
        <h2 style={{ margin: 0 }}>{t('map')}</h2>
        {(['live', 'history', 'coverage'] as const).map((x) => (
          <button key={x} className={tab === x ? '' : 'secondary'} onClick={() => setTab(x)}>{t(x)}</button>
        ))}
      </div>
      {tab === 'live' && <Live />}
      {tab === 'history' && <HistoryView />}
      {tab === 'coverage' && <Coverage />}
    </>
  )
}

function Live() {
  const t = useAT()
  const config = useGet<ClientConfig>('/config')
  const [items, setItems] = useState<LivePosition[]>([])
  const [error, setError] = useState<Error | null>(null)
  const [at, setAt] = useState<Date | null>(null)
  const seconds = config.data?.live_position_refresh_seconds
  useEffect(() => {
    if (!seconds) return
    let live = true
    const load = () => api<LivePosition[] | Page<LivePosition>>('/locations/live')
      .then((r) => { if (live) { setItems(Array.isArray(r) ? r : r.items); setError(null); setAt(new Date()) } })
      .catch((e) => { if (live) setError(e) })
    load()
    const h = setInterval(load, seconds * 1000)
    return () => { live = false; clearInterval(h) }
  }, [seconds])
  const fit = useMemo(() => items.map((p) => [p.lat, p.lng] as [number, number]), [items])
  return (
    <>
      <ErrorBox error={config.error || error} />
      {at && <p className="muted">{t('last_seen')}: {at.toLocaleTimeString()} · {seconds}s</p>}
      <BaseMap fit={fit}>
        {items.map((p) => (
          <CircleMarker key={p.surveyor.id} center={[p.lat, p.lng]} radius={9}
            pathOptions={{ color: p.online ? '#17602b' : '#8a8f98', fillOpacity: 0.8, fillColor: p.checked_in ? (p.online ? '#2fa84f' : '#b6bcc4') : '#ffffff' }}>
            <Popup><b>{p.surveyor.full_name}</b><br />{p.online ? t('online') : t('offline')}{p.checked_in ? ` · ${t('checked_in')}` : ''}<br />{fmtTime(p.recorded_at)}{p.accuracy_m != null && <> · ±{Math.round(p.accuracy_m)} m</>}</Popup>
          </CircleMarker>
        ))}
      </BaseMap>
      <div className="card table-wrap" style={{ marginTop: '1rem' }}>
        <table><thead><tr><th>{t('surveyor')}</th><th>{t('status')}</th><th>{t('last_seen')}</th><th>{t('accuracy')}</th></tr></thead>
          <tbody>{items.map((p) => (
            <tr key={p.surveyor.id}>
              <td>{p.surveyor.full_name}</td>
              <td><Badge tone={p.online ? 'ok' : 'bad'}>{p.online ? t('online') : t('offline')}</Badge>{p.checked_in && <Badge tone="ok">{t('checked_in')}</Badge>}</td>
              <td>{fmtTime(p.recorded_at)}</td><td>{p.accuracy_m != null ? Math.round(p.accuracy_m) : ''}</td>
            </tr>
          ))}</tbody></table>
      </div>
    </>
  )
}

function HistoryView() {
  const t = useAT()
  const surveyors = useGet<Page<User>>('/users?role=surveyor&limit=200')
  const [surveyor, setSurveyor] = useState('')
  const config = useGet<ClientConfig>('/config')
  const [picked, setDate] = useState('')
  const date = picked || today(config.data?.timezone)
  const h = useGet<History>(surveyor ? `/locations/history${qs({ surveyor_id: surveyor, date })}` : null)
  const trail = useMemo(() => (h.data?.points ?? []).map((p) => [p.lat, p.lng] as [number, number]), [h.data])
  const fit = useMemo(() => [...trail, ...(h.data?.surveys ?? []).map((s) => [s.lat, s.lng] as [number, number])], [trail, h.data])
  const wd = h.data?.work_day
  return (
    <>
      <div className="row">
        <label>{t('surveyor')}<select value={surveyor} onChange={(e) => setSurveyor(e.target.value)}><option value="">{t('choose')}</option>{(surveyors.data?.items ?? []).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select></label>
        <label>{t('date')}<input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
      </div>
      <ErrorBox error={surveyors.error || h.error} />
      {h.data && (
        <p className="muted">
          {t('points')}: {h.data.points.length} · {t('surveys')}: {h.data.surveys.length}
          {wd && <> · {t('check_in')}: {fmtTime(wd.checked_in_at)} · {t('check_out')}: {wd.checked_out_at ? fmtTime(wd.checked_out_at) : '—'}{wd.auto_closed ? ` (${t('auto_closed')})` : ''}</>}
        </p>
      )}
      <BaseMap fit={fit}>
        {trail.length > 1 && <Polyline positions={trail} pathOptions={{ color: '#1f4e79', weight: 4 }} />}
        {wd?.check_in_location && <CircleMarker center={[wd.check_in_location.lat, wd.check_in_location.lng]} radius={8} pathOptions={{ color: '#17602b', fillColor: '#2fa84f', fillOpacity: 1 }}><Popup>{t('check_in')} {fmtTime(wd.checked_in_at)}</Popup></CircleMarker>}
        {(h.data?.surveys ?? []).map((s) => (
          <CircleMarker key={s.id} center={[s.lat, s.lng]} radius={7} pathOptions={{ color: '#7a1f1f', fillColor: '#d9534f', fillOpacity: 0.9 }}>
            <Popup><Link to={`/admin/surveys/${s.id}`}>{t('open')}</Link><br />{fmtTime(s.submitted_at)}</Popup>
          </CircleMarker>
        ))}
      </BaseMap>
    </>
  )
}

function Coverage() {
  const t = useAT()
  const projects = useGet<Page<Project>>('/projects?limit=200')
  const surveyors = useGet<Page<User>>('/users?role=surveyor&limit=200')
  const [f, setF] = useState({ project_id: '', surveyor_id: '', from: '', to: '' })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const c = useGet<FeatureCollection>(`/locations/coverage${qs({ project_id: f.project_id, surveyor_id: f.surveyor_id, from: f.from, to: f.to })}`)
  const fit = useMemo(() => {
    const out: [number, number][] = []
    const walk = (x: unknown): void => {
      if (Array.isArray(x) && typeof x[0] === 'number' && typeof x[1] === 'number') out.push([x[1] as number, x[0] as number])
      else if (Array.isArray(x)) x.forEach(walk)
    }
    for (const feat of c.data?.features ?? []) if (feat.geometry && 'coordinates' in feat.geometry) walk(feat.geometry.coordinates)
    return out
  }, [c.data])
  return (
    <>
      <div className="row">
        <label>{t('project')}<select value={f.project_id} onChange={set('project_id')}><option value="">{t('all')}</option>{(projects.data?.items ?? []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>{t('surveyor')}<select value={f.surveyor_id} onChange={set('surveyor_id')}><option value="">{t('all')}</option>{(surveyors.data?.items ?? []).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select></label>
        <label>{t('from')}<input type="date" value={f.from} onChange={set('from')} /></label>
        <label>{t('to')}<input type="date" value={f.to} onChange={set('to')} /></label>
      </div>
      <ErrorBox error={c.error} />
      <BaseMap fit={fit}>
        {c.data && (
          <GeoJSON key={JSON.stringify(f) + (c.data.features?.length ?? 0)} data={c.data}
            style={() => ({ color: '#1f4e79', weight: 3, opacity: 0.7 })}
            pointToLayer={(_, latlng) => L.circleMarker(latlng, { radius: 6, color: '#7a1f1f', fillColor: '#d9534f', fillOpacity: 0.9 })}
            onEachFeature={(feat, layer) => {
              const p = feat.properties ?? {}
              const esc = (v: unknown) => String(v ?? '').replace(/[<>&"]/g, '')
              const name = esc(p.full_name ?? p.surveyor_name ?? p.surveyor?.full_name)
              if (p.kind === 'survey' && p.survey_id) {
                const flags = Array.isArray(p.flags) && p.flags.length ? `<br/>${esc(p.flags.join(', '))}` : ''
                layer.bindPopup(`<a href="/admin/surveys/${esc(p.survey_id)}">${t('open')}</a> ${name}<br/>${p.submitted_at ? fmtTime(p.submitted_at) : ''}${flags}`)
              } else if (name || p.day) layer.bindPopup(`${name} ${esc(p.day)}`)
            }} />
        )}
      </BaseMap>
    </>
  )
}
