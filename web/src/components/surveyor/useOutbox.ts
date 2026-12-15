import { useEffect, useState } from 'react'
import { db, lastSyncAt, onOutboxChange, type OutboxItem } from '../../lib/outbox'

export type OutboxState = { pending: number; rejected: OutboxItem[]; items: OutboxItem[]; lastSync: number | null; online: boolean; refs: Map<string, string> }

/** Live view of the outbox for the sync bar and submission lists. */
export function useOutbox(): OutboxState {
  const [s, setS] = useState<OutboxState>({ pending: 0, rejected: [], items: [], lastSync: lastSyncAt(), online: navigator.onLine, refs: new Map() })
  useEffect(() => {
    let alive = true
    const load = async () => {
      const items = await db.items.orderBy('created_at').toArray()
      const refs = new Map((await db.refs.toArray()).map((r) => [r.client_id, r.server_id]))
      if (!alive) return
      setS({ pending: items.filter((i) => i.status === 'pending').length, rejected: items.filter((i) => i.status === 'rejected'), items, lastSync: lastSyncAt(), online: navigator.onLine, refs })
    }
    void load()
    const off = onOutboxChange(() => void load())
    const t = window.setInterval(() => void load(), 5000)
    window.addEventListener('online', load); window.addEventListener('offline', load)
    return () => { alive = false; off(); window.clearInterval(t); window.removeEventListener('online', load); window.removeEventListener('offline', load) }
  }, [])
  return s
}
