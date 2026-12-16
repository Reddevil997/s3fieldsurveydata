import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useSession } from '../../lib/session'
import { useAT } from '../../i18n/admin'
import { useGet } from '../../components/admin/hooks'
import { Empty, ErrorBox, Loading } from '../../components/admin/ui'
import type { Dashboard as D } from '../../components/admin/types'

const cell = (v: unknown) => (v === null || v === undefined ? '' : typeof v === 'object' ? JSON.stringify(v) : String(v))

export default function Dashboard() {
  const t = useAT()
  const { data, error, loading, reload } = useGet<D>('/dashboard')
  const rows = data?.by_project ?? []
  // Columns come from what the server sends; ids are used for links, not shown.
  const cols = Array.from(new Set(rows.flatMap((r) => Object.keys(r)))).filter((c) => c !== 'project_id' && c !== 'id')
  return (
    <>
      <div className="row"><h2 style={{ margin: 0 }}>{t('dashboard')}</h2><button className="secondary small" onClick={reload}>{t('refresh')}</button></div>
      <ErrorBox error={error} />
      <Loading on={loading && !data} />
      {data && (
        <>
          <div className="grid">
            <div className="stat"><b>{data.surveys_today}</b>{t('surveys_today')}</div>
            <div className="stat"><b>{data.surveys_total}</b>{t('surveys_total')}</div>
            {data.flagged_today !== undefined && <div className="stat"><b>{data.flagged_today}</b>{t('flagged_today')}</div>}
            <div className="stat"><b>{data.active_projects}</b>{t('active_projects')}</div>
            <div className="stat"><b>{data.checked_in_now}</b>{t('checked_in_now')}</div>
            <div className="stat"><b>{data.unsynced_rejections}</b>{t('unsynced_rejections')}</div>
          </div>
          <GettingStarted />
          <div className="card" style={{ marginTop: '1rem' }}>
            <h3>{t('by_project')}</h3>
            <Empty show={rows.length === 0} />
            {rows.length > 0 && (
              <div className="table-wrap"><table>
                <thead><tr>{cols.map((c) => <th key={c}>{c.replace(/_/g, ' ')}</th>)}</tr></thead>
                <tbody>{rows.map((r, i) => {
                  const pid = (r.project_id ?? r.id) as string | undefined
                  return <tr key={pid ?? i}>{cols.map((c, j) => (
                    <td key={c}>{j === 0 && pid ? <Link to={`/admin/projects/${pid}`}>{cell(r[c])}</Link> : cell(r[c])}</td>
                  ))}</tr>
                })}</tbody>
              </table></div>
            )}
          </div>
        </>
      )}
    </>
  )
}

// Where things live in the app. Links are shown only for screens this user may open.
function GettingStarted() {
  const t = useAT()
  const { can } = useSession()
  const [open, setOpen] = useState(() => localStorage.getItem('fs.gs.hidden') !== '1')
  const toggle = () => { localStorage.setItem('fs.gs.hidden', open ? '1' : '0'); setOpen(!open) }
  return (
    <div className="card" style={{ marginTop: '1rem' }}>
      <div className="row" style={{ marginBottom: 0 }}><h3 style={{ margin: 0 }}>{t('getting_started')}</h3>
        <button className="small secondary" onClick={toggle}>{open ? t('close') : t('open')}</button></div>
      {open && (
        <ol className="steps">
          {can('users.manage_surveyors') && <li><Link to="/admin/users">Users</Link> → <b>New user</b>: create admins, assistant admins and surveyors. A temporary password is generated; they choose their own at first login. Use <b>Reset password</b> when someone forgets theirs.</li>}
          <li><Link to="/admin/projects">Projects</Link> → <b>New project</b>: brief, target audience, goals and target count. Open the project to assign surveyors and upload documents.</li>
          {can('questionnaires.edit') && <li>Inside the project, under <b>Questionnaires</b>, type a title and press <b>Create</b>. The builder opens: add sections and questions (single or multiple choice, rating, short or long text, number), branching with <b>Show only if</b>, then <b>Validate</b> and <b>Save draft</b>.</li>}
          {can('questionnaires.approve') && <li><Link to="/admin/approvals">Approvals</Link>: approve the draft. Surveyors only see the approved version. Set the project status to <b>active</b> so assigned surveyors see it.</li>}
          {can('connector.use') && <li><Link to="/admin/claude">Connect Claude</Link>: let Claude draft questionnaires from the project brief and documents, and analyse results.</li>}
          {can('settings.manage') && <li><Link to="/admin/settings">Settings</Link>: location interval, check-out hour, languages, password rules, speech-to-text and upload limits.</li>}
        </ol>
      )}
    </div>
  )
}
