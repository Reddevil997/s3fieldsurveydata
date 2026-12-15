import { useState } from 'react'
import { api, type Page } from '../../lib/api'
import { useAT } from '../../i18n/admin'
import { openFile, useAction, useGet } from '../../components/admin/hooks'
import { ErrorBox } from '../../components/admin/ui'
import type { Project } from '../../components/admin/types'

export default function Exports() {
  const t = useAT()
  const projects = useGet<Page<Project>>('/projects?limit=200')
  const [f, setF] = useState({ project_id: '', from: '', to: '', format: 'xlsx' })
  const [done, setDone] = useState<{ file_id: string; name: string }[]>([])
  const act = useAction()
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  return (
    <>
      <h2>{t('exports')}</h2>
      <form className="card" onSubmit={async (e) => {
        e.preventDefault()
        const body = { project_id: f.project_id, format: f.format, from: f.from || null, to: f.to || null }
        const r = await act.run(() => api<{ file_id: string; filename?: string; rows?: number }>('/exports', { method: 'POST', json: body }))
        if (r) {
          const name = projects.data?.items.find((p) => p.id === f.project_id)?.name ?? f.project_id
          setDone((d) => [{ file_id: r.value.file_id, name: `${r.value.filename ?? `${name} · ${f.format}`}${r.value.rows !== undefined ? ` · ${r.value.rows} ${t('rows')}` : ''}` }, ...d])
        }
      }}>
        <div className="row">
          <label>{t('project')}<select required value={f.project_id} onChange={set('project_id')}>
            <option value="">{t('choose')}</option>{(projects.data?.items ?? []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select></label>
          <label>{t('from')}<input type="date" value={f.from} onChange={set('from')} /></label>
          <label>{t('to')}<input type="date" value={f.to} onChange={set('to')} /></label>
          <label>{t('format')}<select value={f.format} onChange={set('format')}><option value="xlsx">Excel (xlsx)</option><option value="csv">CSV</option></select></label>
          <button type="submit" disabled={act.busy}>{t('export')}</button>
        </div>
        <ErrorBox error={projects.error || act.error} />
      </form>
      {done.length > 0 && (
        <div className="card"><ul>{done.map((d) => (
          <li key={d.file_id}>{d.name} — <button className="small" onClick={() => act.run(() => openFile(d.file_id))}>{t('download')}</button></li>
        ))}</ul></div>
      )}
    </>
  )
}
