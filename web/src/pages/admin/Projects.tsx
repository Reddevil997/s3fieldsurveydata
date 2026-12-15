import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '../../lib/api'
import { useSession } from '../../lib/session'
import { useAT } from '../../i18n/admin'
import { qs, statusTone, useAction, usePaged } from '../../components/admin/hooks'
import { Badge, Empty, ErrorBox, Loading, MoreButton } from '../../components/admin/ui'
import ProjectForm from '../../components/admin/ProjectForm'
import type { Project } from '../../components/admin/types'

export default function Projects() {
  const t = useAT()
  const { can } = useSession()
  const nav = useNavigate()
  const [status, setStatus] = useState(''); const [q, setQ] = useState(''); const [query, setQuery] = useState('')
  const list = usePaged<Project>(`/projects${qs({ status, q: query })}`)
  const [creating, setCreating] = useState(false)
  const act = useAction()
  return (
    <>
      <div className="row">
        <h2 style={{ margin: 0 }}>{t('projects')}</h2>
        {can('projects.edit') && <button onClick={() => setCreating((x) => !x)}>{t('new_project')}</button>}
      </div>
      {creating && (
        <div className="card">
          <h3>{t('new_project')}</h3>
          <ProjectForm busy={act.busy} onCancel={() => setCreating(false)} onSubmit={async (body) => {
            const r = await act.run(() => api<Project>('/projects', { method: 'POST', json: body }))
            if (r) nav(`/admin/projects/${r.value.id}`)
          }} />
          <ErrorBox error={act.error} />
        </div>
      )}
      <form className="row" onSubmit={(e) => { e.preventDefault(); setQuery(q) }}>
        <label>{t('status')}<select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">{t('all')}</option><option>draft</option><option>active</option><option>closed</option></select></label>
        <label>{t('search')}<input value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <button type="submit">{t('search')}</button>
      </form>
      <ErrorBox error={list.error} />
      <div className="card table-wrap">
        <table>
          <thead><tr><th>{t('name')}</th><th>{t('status')}</th><th>{t('target_count')}</th><th>{t('target_audience')}</th></tr></thead>
          <tbody>{list.items.map((p) => (
            <tr key={p.id}>
              <td><Link to={`/admin/projects/${p.id}`}>{p.name}</Link></td>
              <td><Badge tone={statusTone(p.status)}>{p.status}</Badge></td>
              <td>{p.target_count}</td><td>{p.target_audience}</td>
            </tr>
          ))}</tbody>
        </table>
        <Empty show={!list.loading && list.items.length === 0} />
        <Loading on={list.loading} />
        <MoreButton hasMore={list.hasMore} onClick={list.more} busy={list.loading} />
      </div>
    </>
  )
}
