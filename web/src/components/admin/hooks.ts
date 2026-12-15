// Small data hooks for the admin screens. They only transport and display server data.
import { useCallback, useEffect, useState } from 'react'
import { api, HttpError, type Page } from '../../lib/api'

export type Loaded<T> = { data: T | null; error: HttpError | Error | null; loading: boolean; reload: () => void }

/** GET a path and keep the result. Pass null to skip loading. */
export function useGet<T>(path: string | null): Loaded<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<HttpError | Error | null>(null)
  const [loading, setLoading] = useState(!!path)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    if (!path) return
    let live = true
    Promise.resolve().then(() => { if (live) setLoading(true) })
    api<T>(path)
      .then((d) => { if (live) { setData(d); setError(null) } })
      .catch((e) => { if (live) setError(e) })
      .finally(() => { if (live) setLoading(false) })
    return () => { live = false }
  }, [path, tick])
  const reload = useCallback(() => setTick((n) => n + 1), [])
  return { data, error, loading, reload }
}

/** Cursor-paged list: `items` accumulates as the user loads more pages. */
export function usePaged<T>(path: string) {
  const [items, setItems] = useState<T[]>([])
  const [cursor, setCursor] = useState<string | null>(null)
  const [error, setError] = useState<HttpError | Error | null>(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)
  const fetchPage = useCallback(async (after: string | null) => {
    const sep = path.includes('?') ? '&' : '?'
    const url = after ? `${path}${sep}cursor=${encodeURIComponent(after)}` : path
    return api<Page<T>>(url)
  }, [path])
  useEffect(() => {
    let live = true
    Promise.resolve().then(() => { if (live) setLoading(true) })
    fetchPage(null)
      .then((p) => { if (live) { setItems(p.items); setCursor(p.next_cursor); setError(null) } })
      .catch((e) => { if (live) { setItems([]); setError(e) } })
      .finally(() => { if (live) setLoading(false) })
    return () => { live = false }
  }, [fetchPage, tick])
  const more = async () => {
    if (!cursor) return
    setLoading(true)
    try { const p = await fetchPage(cursor); setItems((x) => [...x, ...p.items]); setCursor(p.next_cursor) }
    catch (e) { setError(e as Error) } finally { setLoading(false) }
  }
  return { items, hasMore: !!cursor, more, error, loading, reload: () => setTick((n) => n + 1) }
}

/** Run a write and capture its error for display. */
export function useAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<HttpError | Error | null>(null)
  /** Resolves to `{ value }` on success and `null` on failure (the error is kept in `error`). */
  const run = async <R,>(fn: () => Promise<R>): Promise<{ value: R } | null> => {
    setBusy(true); setError(null)
    try { return { value: await fn() } } catch (e) { setError(e as Error); return null } finally { setBusy(false) }
  }
  return { busy, error, run, clear: () => setError(null) }
}

/** Build a query string from the non-empty values. */
export function qs(params: Record<string, string | number | null | undefined>) {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') p.set(k, String(v))
  const s = p.toString()
  return s ? `?${s}` : ''
}

export const fmtTime = (iso?: string | null) => (iso ? new Date(iso).toLocaleString() : '')
export const splitList = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean)

/** Ask the server for a short-lived link to a stored file and open it. */
export async function openFile(fileId: string) {
  const r = await api<{ url: string }>(`/files/${fileId}/url`)
  window.open(r.url, '_blank', 'noopener')
}

/** Upload a file through the resumable /uploads API and return its file_id. */
export async function uploadFile(file: File, purpose: 'document' | 'attachment', onProgress?: (pct: number) => void) {
  const start = await api<{ upload_id: string; received_bytes: number; chunk_bytes: number }>('/uploads', {
    method: 'POST',
    json: { client_id: crypto.randomUUID(), filename: file.name, content_type: file.type || 'application/octet-stream', total_bytes: file.size, purpose },
  })
  let offset = start.received_bytes
  while (offset < file.size) {
    const chunk = file.slice(offset, offset + start.chunk_bytes)
    try {
      const r = await api<{ received_bytes: number }>(`/uploads/${start.upload_id}?offset=${offset}`, {
        method: 'PUT', body: chunk, headers: { 'Content-Type': 'application/octet-stream' },
      })
      offset = r.received_bytes
    } catch (e) {
      // 409 tells us where the server actually is; resume from there.
      const rb = (e as HttpError).status === 409 ? Number((e as HttpError).error.details?.find((d) => d.field === 'received_bytes')?.issue) : NaN
      if (Number.isFinite(rb)) offset = rb; else throw e
    }
    onProgress?.(Math.round((offset / Math.max(file.size, 1)) * 100))
  }
  const done = await api<{ file_id: string }>(`/uploads/${start.upload_id}/complete`, { method: 'POST' })
  return done.file_id
}

export const statusTone = (s: string): 'ok' | 'warn' | 'bad' =>
  s === 'active' || s === 'approved' ? 'ok' : s === 'closed' || s === 'retired' ? 'bad' : 'warn'

/** Accept either a bare array or a page `{items}` from list endpoints. */
export const asItems = <T,>(x: T[] | { items: T[] } | null | undefined): T[] => (Array.isArray(x) ? x : x?.items ?? [])

export const newClientId = () => crypto.randomUUID()

/** Local-day bounds as ISO times; `to` is inclusive for the user, so send the end of that day. */
export const dayStart = (d: string) => (d ? new Date(`${d}T00:00:00`).toISOString() : '')
export const dayEnd = (d: string) => (d ? new Date(`${d}T23:59:59.999`).toISOString() : '')
