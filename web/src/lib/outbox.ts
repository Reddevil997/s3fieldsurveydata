// Offline outbox: every device-created item is stored here until the server confirms it.
// Each item has a device-generated client_id used by the server as the idempotency key.
//
// Items may depend on earlier items whose server ids are not known yet (an insight on a survey
// that has not synced, a recording whose file is still uploading). Such references are written
// as the string `@ref:<client_id>` anywhere in `path` or `body`; they are replaced with the
// server id once the referenced item is confirmed. Items of kind `upload` carry a blob and are
// sent in chunks through /v1/uploads; their confirmed server id is the `file_id`.
import Dexie, { type Table } from 'dexie'
import { api, HttpError } from './api'

export type Method = 'POST' | 'PUT' | 'PATCH' | 'DELETE'

export type OutboxItem = {
  client_id: string
  kind: string            // e.g. 'survey', 'location_batch', 'insight', 'upload', 'work_day.check_in'
  path: string            // API path to call
  method?: Method         // default POST
  body: unknown
  meta?: Record<string, unknown> // local-only data for the UI (never sent)
  created_at: number
  attempts: number
  next_attempt_at: number
  status: 'pending' | 'rejected'
  error?: unknown
  owner?: string          // user id that created the item; only that user's session sends it
}

export type UploadBody = { filename: string; content_type: string; purpose: 'recording' | 'attachment' | 'voice_note' | 'document' }

class OutboxDB extends Dexie {
  items!: Table<OutboxItem, string>
  blobs!: Table<{ client_id: string; blob: Blob }, string>
  refs!: Table<{ client_id: string; server_id: string; kind: string; at: number }, string>
  constructor() {
    super('fieldsurvey-outbox')
    this.version(1).stores({ items: 'client_id, status, next_attempt_at, created_at', blobs: 'client_id' })
    this.version(2).stores({ items: 'client_id, status, next_attempt_at, created_at, kind', blobs: 'client_id', refs: 'client_id' })
  }
}
export const db = new OutboxDB()

export const newId = () => crypto.randomUUID()

/** Id of the logged-in user (cached by the session), or null when logged out. */
export function currentUserId(): string | null {
  try { return JSON.parse(localStorage.getItem('fs.me') ?? 'null')?.user?.id ?? null } catch { return null }
}
const mine = (it: OutboxItem, uid: string | null) => uid !== null && (it.owner ?? uid) === uid
export const ref = (client_id: string) => `@ref:${client_id}`

const listeners = new Set<() => void>()
/** Subscribe to outbox changes (enqueue, confirm, reject). Returns an unsubscribe function. */
export function onOutboxChange(fn: () => void) { listeners.add(fn); return () => { listeners.delete(fn) } }
const notify = () => listeners.forEach((fn) => fn())

export async function enqueue(kind: string, path: string, body: unknown, opts: { client_id?: string; method?: Method; meta?: Record<string, unknown> } = {}) {
  const client_id = opts.client_id ?? newId()
  await db.items.put({ client_id, kind, path, method: opts.method, body, meta: opts.meta, created_at: Date.now(), attempts: 0, next_attempt_at: 0, status: 'pending', owner: currentUserId() ?? undefined })
  notify()
  void flush()
  return client_id
}

/** Store a blob and queue its chunked upload. Returns the upload's client_id (use `ref()` on it for the file_id). */
export async function enqueueUpload(blob: Blob, body: UploadBody, meta?: Record<string, unknown>) {
  const client_id = newId()
  await db.transaction('rw', db.blobs, db.items, async () => {
    await db.blobs.put({ client_id, blob })
    await db.items.put({ client_id, kind: 'upload', path: '/uploads', body, meta, created_at: Date.now(), attempts: 0, next_attempt_at: 0, status: 'pending', owner: currentUserId() ?? undefined })
  })
  notify()
  void flush()
  return client_id
}

const inflight = new Set<string>()

/**
 * Append entries to the newest pending item of `kind` that has not been sent yet, or start a new
 * one. Used to batch location points into one request.
 */
export async function appendToBatch<T>(kind: string, path: string, listKey: string, entries: T[], maxEntries = 100) {
  const last = (await db.items.where('kind').equals(kind).sortBy('created_at')).reverse()
    .find((it) => it.status === 'pending' && it.attempts === 0 && !inflight.has(it.client_id) && mine(it, currentUserId()))
  const list = last ? ((last.body as Record<string, T[]>)[listKey] ?? []) : []
  if (last && list.length + entries.length <= maxEntries) {
    await db.items.update(last.client_id, { body: { ...(last.body as object), [listKey]: [...list, ...entries] } })
    notify()
    return last.client_id
  }
  return enqueue(kind, path, { [listKey]: entries })
}

class Unresolved extends Error {}

async function resolveRefs<T>(value: T): Promise<T> {
  if (typeof value === 'string') {
    if (!value.includes('@ref:')) return value
    const parts = value.split(/(@ref:[0-9a-f-]{36})/)
    const out: string[] = []
    for (const p of parts) {
      if (p.startsWith('@ref:')) {
        const r = await db.refs.get(p.slice(5))
        if (!r) throw new Unresolved(p.slice(5))
        out.push(r.server_id)
      } else out.push(p)
    }
    return out.join('') as T
  }
  if (Array.isArray(value)) return Promise.all(value.map(resolveRefs)) as Promise<T>
  if (value && typeof value === 'object') {
    const o: Record<string, unknown> = {}
    for (const [k, v] of Object.entries(value)) o[k] = await resolveRefs(v)
    return o as T
  }
  return value
}

async function sendUpload(it: OutboxItem): Promise<string> {
  const rec = await db.blobs.get(it.client_id)
  if (!rec) throw new HttpError(400, { code: 'bad_request', message: 'The file is no longer stored on this device', details: [], request_id: '' })
  const blob = rec.blob
  const b = it.body as UploadBody
  const startBody = { client_id: it.client_id, filename: b.filename, content_type: b.content_type || 'application/octet-stream', total_bytes: blob.size, purpose: b.purpose }
  // Starting is idempotent by client_id: a repeat returns the current state, so this also resumes.
  const start = await api<{ upload_id: string; received_bytes: number; chunk_bytes: number; file_id?: string | null }>('/uploads', { method: 'POST', json: startBody })
  if (start.file_id) return start.file_id // already completed earlier
  let offset = start.received_bytes
  const size = start.chunk_bytes > 0 ? start.chunk_bytes : 1024 * 1024
  while (offset < blob.size) {
    const chunk = blob.slice(offset, Math.min(offset + size, blob.size))
    try {
      const r = await api<{ received_bytes: number }>(`/uploads/${start.upload_id}?offset=${offset}`, {
        method: 'PUT', body: chunk, headers: { 'Content-Type': 'application/octet-stream' },
      })
      offset = r.received_bytes
    } catch (e) {
      if (!(e instanceof HttpError) || e.status !== 409) throw e
      // 409: the server holds a different offset (an earlier chunk did arrive); resume from it.
      const fromError = Number(e.error.details?.[0]?.issue)
      offset = Number.isFinite(fromError) ? fromError : (await api<{ received_bytes: number }>(`/uploads/${start.upload_id}`)).received_bytes
    }
  }
  const done = await api<{ file_id: string }>(`/uploads/${start.upload_id}/complete`, { method: 'POST' })
  return done.file_id
}

function serverIdOf(res: unknown): string | null {
  if (res && typeof res === 'object') {
    const r = res as Record<string, unknown>
    if (typeof r.id === 'string') return r.id
    if (typeof r.file_id === 'string') return r.file_id
  }
  return null
}

const LAST_SYNC_KEY = 'fs.lastSync'
export const lastSyncAt = () => { const v = localStorage.getItem(LAST_SYNC_KEY); return v ? Number(v) : null }

const isPermanent = (e: unknown) =>
  e instanceof HttpError && e.status >= 400 && e.status < 500 && ![401, 408, 423, 429].includes(e.status)

let flushing = false
export async function flush() {
  if (flushing || !navigator.onLine) return
  flushing = true
  let progressed = false
  try {
    const uid = currentUserId()
    // Items wait for the user who created them: another user's session never uploads them.
    const due = (await db.items.where('status').equals('pending').sortBy('created_at')).filter((it) => mine(it, uid))
    const rejected = new Set((await db.items.where('status').equals('rejected').primaryKeys()) as string[])
    const pending = new Set(due.map((d) => d.client_id))
    for (const it of due) {
      if (it.next_attempt_at > Date.now()) continue
      inflight.add(it.client_id)
      try {
        let serverId: string | null
        if (it.kind === 'upload') {
          serverId = await sendUpload(it)
        } else {
          const path = await resolveRefs(it.path)
          const body = await resolveRefs(it.body)
          const method = it.method ?? 'POST'
          const res = await api(path, { method, json: method === 'DELETE' ? undefined : body })
          serverId = serverIdOf(res)
        }
        await db.transaction('rw', db.items, db.refs, db.blobs, async () => {
          if (serverId) await db.refs.put({ client_id: it.client_id, server_id: serverId, kind: it.kind, at: Date.now() })
          await db.items.delete(it.client_id) // removed only after the server confirms
          if (it.kind === 'upload') await db.blobs.delete(it.client_id)
        })
        progressed = true
        localStorage.setItem(LAST_SYNC_KEY, String(Date.now()))
      } catch (e) {
        if (e instanceof Unresolved) {
          // Waiting for an earlier item. If that item was rejected, this one can never be sent.
          // A reference that is neither queued nor confirmed was discarded: also unsendable.
          if (rejected.has(e.message) || !pending.has(e.message)) {
            await db.items.update(it.client_id, { status: 'rejected', error: { code: 'dependency_rejected', message: 'An item this depends on was rejected', details: [], request_id: '' } })
            rejected.add(it.client_id)
            progressed = true
          }
          continue
        }
        pending.delete(it.client_id)
        if (isPermanent(e)) {
          await db.items.update(it.client_id, { status: 'rejected', error: (e as HttpError).error })
          rejected.add(it.client_id)
          progressed = true
        } else {
          await db.items.update(it.client_id, { attempts: it.attempts + 1, next_attempt_at: Date.now() + backoff(it.attempts) })
          break // keep order; retry later
        }
      } finally {
        inflight.delete(it.client_id)
      }
    }
  } finally {
    flushing = false
    if (progressed) notify()
  }
}

const backoff = (n: number) => Math.min(5000 * 2 ** n, 300000) // 5 s rising to 5 min

export const pendingCount = async () => {
  const uid = currentUserId()
  return (await db.items.where('status').equals('pending').toArray()).filter((it) => mine(it, uid)).length
}
export const rejectedItems = () => db.items.where('status').equals('rejected').sortBy('created_at')
export const serverIdFor = async (client_id: string) => (await db.refs.get(client_id))?.server_id ?? null

/** Put a rejected item back in the queue (e.g. after an admin fixed an assignment). */
export async function retryItem(client_id: string) {
  await db.items.update(client_id, { status: 'pending', attempts: 0, next_attempt_at: 0, error: undefined })
  notify()
  void flush()
}

/** Remove a rejected item from this device for good. */
export async function discardItem(client_id: string) {
  await db.transaction('rw', db.items, db.blobs, async () => {
    await db.items.delete(client_id)
    await db.blobs.delete(client_id)
  })
  notify()
}

export function startSyncLoop() {
  window.addEventListener('online', () => void flush())
  setInterval(() => void flush(), 5000)
  if (navigator.storage?.persist) void navigator.storage.persist()
}
