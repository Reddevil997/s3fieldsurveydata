// Approval queue: questionnaire versions waiting for approval, across all projects.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Page } from '../../lib/api'
import { useAT } from '../../i18n/admin'
import { asItems, fmtTime, useAction, usePaged } from '../../components/admin/hooks'
import { Empty, ErrorBox, Loading, MoreButton } from '../../components/admin/ui'
import type { Impression, Project, Questionnaire } from '../../components/admin/types'

type Pending = { project: Project; questionnaire: Questionnaire }

async function loadPending(): Promise<Pending[]> {
  const projects: Project[] = []
  let cursor: string | null = null
  do {
    const page: Page<Project> = await api<Page<Project>>(`/projects?limit=200${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`)
    projects.push(...page.items); cursor = page.next_cursor
  } while (cursor)
  const lists = await Promise.all(projects.map(async (p) => {
    const qs = asItems(await api<Questionnaire[] | Page<Questionnaire>>(`/projects/${p.id}/questionnaires`))
    return qs.filter((q) => q.latest_version?.status === 'pending_approval').map((q) => ({ project: p, questionnaire: q }))
  }))
  return lists.flat()
}

export default function Approvals() {
  const t = useAT()
  const [items, setItems] = useState<Pending[] | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const [tick, setTick] = useState(0)
  const act = useAction()
  useEffect(() => {
    let live = true
    loadPending().then((x) => { if (live) { setItems(x); setError(null) } }).catch((e) => { if (live) setError(e) })
    return () => { live = false }
  }, [tick])
  const decide = async (versionId: string, path: 'approve' | 'reject') => {
    const json = path === 'reject' ? { reason: prompt(t('reason')) } : undefined
    if (path === 'reject' && !json?.reason) return
    if (await act.run(() => api(`/questionnaire-versions/${versionId}/${path}`, { method: 'POST', json }))) setTick((n) => n + 1)
  }
  return (
    <>
      <div className="row"><h2 style={{ margin: 0 }}>{t('pending_approvals')}</h2><button className="secondary small" onClick={() => setTick((n) => n + 1)}>{t('refresh')}</button></div>
      <ErrorBox error={error || act.error} />
      <Loading on={!items && !error} />
      <Empty show={!!items && items.length === 0} />
      {items && items.length > 0 && (
        <div className="card table-wrap"><table>
          <thead><tr><th>{t('project')}</th><th>{t('questionnaires')}</th><th>{t('version')}</th><th>{t('actions')}</th></tr></thead>
          <tbody>{items.map(({ project, questionnaire: q }) => (
            <tr key={q.id}>
              <td><Link to={`/admin/projects/${project.id}`}>{project.name}</Link></td>
              <td>{q.title}</td>
              <td><Link to={`/admin/questionnaires/${q.id}/versions/${q.latest_version!.id}`}>v{q.latest_version!.version}</Link></td>
              <td>
                <Link to={`/admin/questionnaires/${q.id}/versions/${q.latest_version!.id}`}>{t('open')}</Link>{' '}
                <button className="small" disabled={act.busy} onClick={() => decide(q.latest_version!.id, 'approve')}>{t('approve')}</button>
                <button className="small danger" disabled={act.busy} onClick={() => decide(q.latest_version!.id, 'reject')}>{t('reject')}</button>
              </td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <ImpressionQueue projects={items?.map((x) => x.project) ?? []} />
    </>
  )
}

/** Impressions (often written by Claude through the connector) that nobody has reviewed yet. */
function ImpressionQueue({ projects }: { projects: Project[] }) {
  const t = useAT()
  const list = usePaged<Impression>('/impressions?reviewed=false')
  const act = useAction()
  const names = new Map(projects.map((p) => [p.id, p.name]))
  return (
    <>
      <div className="row" style={{ marginTop: '1rem' }}><h2 style={{ margin: 0 }}>{t('review_queue')}</h2></div>
      <ErrorBox error={list.error || act.error} />
      <Empty show={!list.loading && !list.error && list.items.length === 0} />
      {list.items.map((m) => (
        <div key={m.id} className="card">
          <div className="row">
            <Link to={`/admin/projects/${m.project_id}`}>{names.get(m.project_id) ?? t('project')}</Link>
            {m.survey_id && <Link to={`/admin/surveys/${m.survey_id}`}>{t('survey')}</Link>}
            <span className="muted">{m.scope} · {m.created_by?.full_name}{m.via ? ` · ${m.via}` : ''} · {fmtTime(m.created_at)}</span>
            <button className="small" style={{ marginLeft: 'auto' }} disabled={act.busy} onClick={async () => {
              if (await act.run(() => api(`/impressions/${m.id}/review`, { method: 'POST' }))) list.reload()
            }}>{t('mark_reviewed')}</button>
          </div>
          <p style={{ whiteSpace: 'pre-wrap' }}>{m.summary}</p>
        </div>
      ))}
      <MoreButton hasMore={list.hasMore} onClick={list.more} busy={list.loading} />
    </>
  )
}
