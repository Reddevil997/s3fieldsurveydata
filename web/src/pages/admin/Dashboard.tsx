import { Link } from 'react-router-dom'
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
