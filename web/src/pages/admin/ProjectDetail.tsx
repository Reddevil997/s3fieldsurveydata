import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, type Page } from '../../lib/api'
import { useSession } from '../../lib/session'
import { useAT } from '../../i18n/admin'
import { asItems, fmtTime, openFile, splitList, statusTone, uploadFile, useAction, useGet } from '../../components/admin/hooks'
import { Badge, Empty, ErrorBox, Loading } from '../../components/admin/ui'
import ProjectForm from '../../components/admin/ProjectForm'
import { starterDefinition } from '../../components/admin/definition'
import type { Assignment, ClientConfig, DocumentItem, Project, ProjectStats, Questionnaire, User } from '../../components/admin/types'

export default function ProjectDetail() {
  const { id } = useParams<{ id: string }>()
  const t = useAT()
  const { can } = useSession()
  const nav = useNavigate()
  const project = useGet<Project>(`/projects/${id}`)
  const stats = useGet<ProjectStats>(`/projects/${id}/stats`)
  const [editing, setEditing] = useState(false)
  const act = useAction()
  const p = project.data

  return (
    <>
      <p><Link to="/admin/projects">← {t('projects')}</Link></p>
      <ErrorBox error={project.error} />
      <Loading on={project.loading && !p} />
      {p && (
        <div className="card">
          {editing ? (
            <ProjectForm initial={p} withStatus busy={act.busy} onCancel={() => setEditing(false)} onSubmit={async (body) => {
              if (await act.run(() => api(`/projects/${id}`, { method: 'PATCH', json: body }))) { setEditing(false); project.reload() }
            }} />
          ) : (
            <>
              <div className="row">
                <h2 style={{ margin: 0 }}>{p.name}</h2><Badge tone={statusTone(p.status)}>{p.status}</Badge>
                {can('projects.edit') && <button className="small secondary" onClick={() => setEditing(true)}>{t('edit')}</button>}
                {can('data.delete') && <button className="small danger" disabled={act.busy} onClick={async () => {
                  if (confirm(t('confirm_delete')) && await act.run(() => api(`/projects/${id}`, { method: 'DELETE' }))) nav('/admin/projects')
                }}>{t('delete')}</button>}
              </div>
              <p><b>{t('brief')}:</b> {p.brief}</p>
              <p><b>{t('target_audience')}:</b> {p.target_audience}</p>
              <p><b>{t('goals')}:</b> {p.goals}</p>
              <p><b>{t('respondent_fields')}:</b> {p.respondent_fields.map((f) => <Badge key={f}>{f}</Badge>)}</p>
            </>
          )}
          <ErrorBox error={act.error} />
        </div>
      )}
      {stats.data && (
        <div className="card">
          <h3>{t('stats')}</h3>
          <div className="grid">
            <div className="stat"><b>{stats.data.surveys_total} / {stats.data.target_count}</b>{t('surveys_total')}</div>
            <div className="stat"><b>{stats.data.surveys_today}</b>{t('surveys_today')}</div>
          </div>
          {stats.data.by_surveyor.length > 0 && (
            <table style={{ marginTop: '.75rem' }}><thead><tr><th>{t('surveyor')}</th><th>{t('count')}</th></tr></thead>
              <tbody>{stats.data.by_surveyor.map((s) => <tr key={s.surveyor_id}><td>{s.full_name}</td><td>{s.count}</td></tr>)}</tbody></table>
          )}
        </div>
      )}
      {id && <Questionnaires projectId={id} />}
      {id && <Assignments projectId={id} />}
      {id && <Documents projectId={id} />}
    </>
  )
}

function Questionnaires({ projectId }: { projectId: string }) {
  const t = useAT()
  const { can } = useSession()
  const nav = useNavigate()
  const list = useGet<Questionnaire[] | Page<Questionnaire>>(`/projects/${projectId}/questionnaires`)
  const config = useGet<ClientConfig>('/config')
  const [title, setTitle] = useState('')
  const act = useAction()
  const items = asItems(list.data)
  return (
    <div className="card">
      <h3>{t('questionnaires')}</h3>
      <ErrorBox error={list.error} />
      <Empty show={!list.loading && !list.error && items.length === 0} />
      {items.length > 0 && (
        <table><thead><tr><th>{t('title')}</th><th>{t('latest')}</th><th>{t('approved')}</th></tr></thead>
          <tbody>{items.map((q) => (
            <tr key={q.id}>
              <td><Link to={`/admin/questionnaires/${q.id}`}>{q.title}</Link></td>
              <td>{q.latest_version && <>v{q.latest_version.version} <Badge tone={statusTone(q.latest_version.status)}>{q.latest_version.status}</Badge></>}</td>
              <td>{q.approved_version ? `v${q.approved_version.version}` : '—'}</td>
            </tr>
          ))}</tbody></table>
      )}
      {can('questionnaires.edit') && (
        <form className="row" style={{ marginTop: '.75rem' }} onSubmit={async (e) => {
          e.preventDefault()
          const r = await act.run(() => api<Questionnaire>(`/projects/${projectId}/questionnaires`, {
            method: 'POST', json: { title, definition: starterDefinition(config.data?.languages), source: 'manual' },
          }))
          if (r) nav(`/admin/questionnaires/${r.value.id}`)
        }}>
          <label>{t('new_questionnaire')}<input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder={t('title')} /></label>
          <button type="submit" disabled={act.busy}>{t('create')}</button>
        </form>
      )}
      <ErrorBox error={act.error} />
    </div>
  )
}

function Assignments({ projectId }: { projectId: string }) {
  const t = useAT()
  const { can } = useSession()
  const list = useGet<Assignment[] | Page<Assignment>>(`/projects/${projectId}/assignments`)
  const surveyors = useGet<Page<User>>(can('projects.assign') ? '/users?role=surveyor&status=active&limit=200' : null)
  const [picked, setPicked] = useState<string[]>([])
  const [starts, setStarts] = useState(''); const [ends, setEnds] = useState('')
  const act = useAction()
  const items = asItems(list.data)
  const assigned = new Set(items.filter((a) => a.active).map((a) => a.surveyor.id))
  const options = (surveyors.data?.items ?? []).filter((u) => !assigned.has(u.id))
  return (
    <div className="card">
      <h3>{t('assignments')}</h3>
      <ErrorBox error={list.error || act.error} />
      <Empty show={!list.loading && !list.error && items.length === 0} />
      {items.length > 0 && (
        <table><thead><tr><th>{t('surveyor')}</th><th>{t('starts_on')}</th><th>{t('ends_on')}</th><th>{t('status')}</th><th /></tr></thead>
          <tbody>{items.map((a) => (
            <tr key={a.id}>
              <td>{a.surveyor.full_name} <span className="muted">@{a.surveyor.username}</span></td>
              <td>{a.starts_on}</td><td>{a.ends_on}</td>
              <td><Badge tone={a.active ? 'ok' : 'bad'}>{a.active ? t('active') : '—'}</Badge></td>
              <td>{can('projects.assign') && a.active && <button className="small secondary" disabled={act.busy} onClick={async () => {
                if (await act.run(() => api(`/projects/${projectId}/assignments/${a.surveyor.id}`, { method: 'DELETE' }))) list.reload()
              }}>{t('remove')}</button>}</td>
            </tr>
          ))}</tbody></table>
      )}
      {can('projects.assign') && (
        <form className="row" style={{ marginTop: '.75rem' }} onSubmit={async (e) => {
          e.preventDefault()
          if (!picked.length) return
          const body = { surveyor_ids: picked, starts_on: starts || null, ends_on: ends || null }
          if (await act.run(() => api(`/projects/${projectId}/assignments`, { method: 'POST', json: body }))) { setPicked([]); list.reload() }
        }}>
          <label>{t('surveyor')}
            <select multiple size={Math.min(6, Math.max(2, options.length))} value={picked}
              onChange={(e) => setPicked(Array.from(e.target.selectedOptions).map((o) => o.value))}>
              {options.map((u) => <option key={u.id} value={u.id}>{u.full_name} (@{u.username})</option>)}
            </select>
          </label>
          <label>{t('starts_on')}<input type="date" value={starts} onChange={(e) => setStarts(e.target.value)} /></label>
          <label>{t('ends_on')}<input type="date" value={ends} onChange={(e) => setEnds(e.target.value)} /></label>
          <button type="submit" disabled={act.busy || !picked.length}>{t('assign')}</button>
        </form>
      )}
    </div>
  )
}

function Documents({ projectId }: { projectId: string }) {
  const t = useAT()
  const { can } = useSession()
  const list = useGet<DocumentItem[] | Page<DocumentItem>>(`/projects/${projectId}/documents`)
  const [title, setTitle] = useState(''); const [tags, setTags] = useState(''); const [file, setFile] = useState<File | null>(null)
  const [pct, setPct] = useState<number | null>(null)
  const act = useAction()
  const items = asItems(list.data)
  const editable = can('projects.edit')
  return (
    <div className="card">
      <h3>{t('documents')}</h3>
      <ErrorBox error={list.error || act.error} />
      <Empty show={!list.loading && !list.error && items.length === 0} />
      {items.length > 0 && (
        <table><thead><tr><th>{t('title')}</th><th>{t('tags')}</th><th>{t('file')}</th><th>{t('created')}</th><th /></tr></thead>
          <tbody>{items.map((d) => (
            <tr key={d.id}>
              <td>{d.title}</td>
              <td>{d.tags.map((x) => <Badge key={x}>{x}</Badge>)}</td>
              <td><a href="#" onClick={(e) => { e.preventDefault(); act.run(() => openFile(d.file.id)) }}>{d.file.filename}</a> <span className="muted">{Math.ceil(d.file.size_bytes / 1024)} KB</span></td>
              <td>{fmtTime(d.created_at)}</td>
              <td>{editable && <>
                <button className="small secondary" onClick={async () => {
                  const nt = prompt(t('title'), d.title); if (nt === null) return
                  const ng = prompt(t('tags'), d.tags.join(', ')); if (ng === null) return
                  if (await act.run(() => api(`/documents/${d.id}`, { method: 'PATCH', json: { title: nt, tags: splitList(ng) } }))) list.reload()
                }}>{t('edit')}</button>
                <button className="small danger" onClick={async () => {
                  if (confirm(t('confirm_delete')) && await act.run(() => api(`/documents/${d.id}`, { method: 'DELETE' }))) list.reload()
                }}>{t('delete')}</button>
              </>}</td>
            </tr>
          ))}</tbody></table>
      )}
      {editable && (
        <form className="row" style={{ marginTop: '.75rem' }} onSubmit={async (e) => {
          e.preventDefault()
          if (!file) return
          const ok = await act.run(async () => {
            const file_id = await uploadFile(file, 'document', setPct)
            await api(`/projects/${projectId}/documents`, { method: 'POST', json: { title: title || file.name, tags: splitList(tags), file_id } })
          })
          setPct(null)
          if (ok) { setTitle(''); setTags(''); setFile(null); (e.target as HTMLFormElement).reset(); list.reload() }
        }}>
          <label>{t('file')}<input type="file" required onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
          <label>{t('title')}<input value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <label>{t('tags')}<input value={tags} onChange={(e) => setTags(e.target.value)} /></label>
          <button type="submit" disabled={act.busy || !file}>{pct !== null ? `${t('uploading')} ${pct}%` : t('upload')}</button>
        </form>
      )}
    </div>
  )
}
