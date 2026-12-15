import { Link } from 'react-router-dom'
import { flush } from '../../lib/outbox'
import { useOutbox } from './useOutbox'
import { fmtTime, useST } from './strings'

/** Always-visible sync state: online status, unsynced count, rejected count and last sync time. */
export default function SyncBar() {
  const t = useST()
  const { pending, rejected, lastSync, online } = useOutbox()
  return (
    <div className={`syncbar ${online ? '' : 'off'}`} role="status">
      <span className={`dot ${online ? 'on' : ''}`} aria-hidden />
      <span>{online ? t('online') : t('offline')}</span>
      <span><b>{pending}</b> {t('unsynced')}</span>
      {rejected.length > 0 && <Link to="/field/submissions" className="bad"><b>{rejected.length}</b> {t('rejected')}</Link>}
      <span className="muted">{t('last_sync')}: {lastSync ? fmtTime(lastSync) : t('never')}</span>
      {pending > 0 && online && <button className="secondary small" onClick={() => void flush()}>{t('sync_now')}</button>}
    </div>
  )
}
