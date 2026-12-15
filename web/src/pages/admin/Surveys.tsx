import { useState } from 'react'
import { Link } from 'react-router-dom'
import { type Page } from '../../lib/api'
import { useAT } from '../../i18n/admin'
import { dayEnd, dayStart, fmtTime, qs, useGet, usePaged } from '../../components/admin/hooks'
import { Badge, Empty, ErrorBox, Loading, MoreButton } from '../../components/admin/ui'
import type { Project, SurveySummary, User } from '../../components/admin/types'

export default function Surveys() {
  const t = useAT()
  const projects = useGet<Page<Project>>('/projects?limit=200')
  const surveyors = useGet<Page<User>>('/users?role=surveyor&limit=200')
  const [f, setF] = useState({ project_id: '', surveyor_id: '', from: '', to: '' })
  const list = usePaged<SurveySummary>(`/surveys${qs({ project_id: f.project_id, surveyor_id: f.surveyor_id, from: dayStart(f.from), to: dayEnd(f.to) })}`)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const projectName = (id: string) => projects.data?.items.find((p) => p.id === id)?.name ?? ''
  return (
    <>
      <h2>{t('surveys')}</h2>
      <div className="row">
        <label>{t('project')}<select value={f.project_id} onChange={set('project_id')}><option value="">{t('all')}</option>{(projects.data?.items ?? []).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        <label>{t('surveyor')}<select value={f.surveyor_id} onChange={set('surveyor_id')}><option value="">{t('all')}</option>{(surveyors.data?.items ?? []).map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}</select></label>
        <label>{t('from')}<input type="date" value={f.from} onChange={set('from')} /></label>
        <label>{t('to')}<input type="date" value={f.to} onChange={set('to')} /></label>
        <button className="secondary" onClick={list.reload}>{t('refresh')}</button>
      </div>
      <ErrorBox error={list.error} />
      <div className="card table-wrap">
        <table>
          <thead><tr><th>{t('respondent')}</th><th>{t('project')}</th><th>{t('surveyor')}</th><th>{t('submitted')}</th><th>{t('language')}</th><th>{t('flags')}</th></tr></thead>
          <tbody>{list.items.map((s) => (
            <tr key={s.id}>
              <td><Link to={`/admin/surveys/${s.id}`}>{s.respondent_code}</Link></td>
              <td>{projectName(s.project_id)}</td><td>{s.surveyor.full_name}</td><td>{fmtTime(s.submitted_at)}</td><td>{s.language}</td>
              <td>{s.flags.map((x) => <Badge key={x} tone="warn">{x}</Badge>)}</td>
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
