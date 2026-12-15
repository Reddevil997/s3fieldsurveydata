import { useState } from 'react'
import { useAT } from '../../i18n/admin'
import { fmtTime, qs, usePaged } from '../../components/admin/hooks'
import { Badge, Empty, ErrorBox, Loading, MoreButton } from '../../components/admin/ui'
import type { AuditEntry } from '../../components/admin/types'

export default function Audit() {
  const t = useAT()
  const [actor, setActor] = useState(''); const [applied, setApplied] = useState('')
  const list = usePaged<AuditEntry>(`/audit${qs({ actor_id: applied })}`)
  return (
    <>
      <div className="row">
        <h2 style={{ margin: 0 }}>{t('audit')}</h2>
        <button className="secondary small" onClick={list.reload}>{t('refresh')}</button>
      </div>
      <form className="row" onSubmit={(e) => { e.preventDefault(); setApplied(actor.trim()) }}>
        <label>{t('actor')} ID<input value={actor} onChange={(e) => setActor(e.target.value)} /></label>
        <button type="submit">{t('search')}</button>
      </form>
      <ErrorBox error={list.error} />
      <div className="card table-wrap">
        <table>
          <thead><tr><th>{t('time')}</th><th>{t('actor')}</th><th>{t('action')}</th><th>{t('target')}</th><th>{t('via')}</th><th>{t('details')}</th></tr></thead>
          <tbody>{list.items.map((a) => (
            <tr key={a.id}>
              <td>{fmtTime(a.created_at)}</td>
              <td>{a.actor?.full_name ?? <code>{a.actor_id ?? 'system'}</code>}</td>
              <td>{a.action}</td>
              <td>{a.target_type} <code className="muted">{a.target_id}</code></td>
              <td><Badge>{a.via}</Badge></td>
              <td>{a.data && Object.keys(a.data).length > 0 && <code>{JSON.stringify(a.data)}</code>}</td>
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
