// Offline outbox: every device-created item is stored here until the server confirms it.
// Each item has a device-generated client_id used by the server as the idempotency key.
import Dexie, { type Table } from 'dexie'
import { api, HttpError } from './api'

export type OutboxItem = {
  client_id: string
  kind: string            // e.g. 'survey', 'location_batch', 'insight_entry', 'work_day.check_in'
  path: string            // API path to POST to
  body: unknown
  created_at: number
  attempts: number
  next_attempt_at: number
  status: 'pending' | 'rejected'
  error?: unknown
}

class OutboxDB extends Dexie {
  items!: Table<OutboxItem, string>
  blobs!: Table<{ client_id: string; blob: Blob }, string>
  constructor() {
    super('fieldsurvey-outbox')
    this.version(1).stores({ items: 'client_id, status, next_attempt_at, created_at', blobs: 'client_id' })
  }
}
export const db = new OutboxDB()

export const newId = () => crypto.randomUUID()

export async function enqueue(kind: string, path: string, body: unknown, client_id = newId()) {
  await db.items.put({ client_id, kind, path, body, created_at: Date.now(), attempts: 0, next_attempt_at: 0, status: 'pending' })
  void flush()
  return client_id
}

const backoff = (n: number) => Math.min(5000 * 2 ** n, 300000) // 5 s rising to 5 min

let flushing = false
export async function flush() {
  if (flushing || !navigator.onLine) return
  flushing = true
  try {
    const due = await db.items.where('status').equals('pending').sortBy('created_at')
    for (const it of due) {
      if (it.next_attempt_at > Date.now()) continue
      try {
        await api(it.path, { method: 'POST', json: it.body })
        await db.items.delete(it.client_id) // removed only after the server confirms
      } catch (e) {
        if (e instanceof HttpError && e.status >= 400 && e.status < 500 && e.status !== 401 && e.status !== 408 && e.status !== 429) {
          await db.items.update(it.client_id, { status: 'rejected', error: e.error })
        } else {
          await db.items.update(it.client_id, { attempts: it.attempts + 1, next_attempt_at: Date.now() + backoff(it.attempts) })
          break // keep order; retry later
        }
      }
    }
  } finally { flushing = false }
}

export const pendingCount = () => db.items.where('status').equals('pending').count()

export function startSyncLoop() {
  window.addEventListener('online', () => void flush())
  setInterval(() => void flush(), 5000)
  if (navigator.storage?.persist) void navigator.storage.persist()
}
