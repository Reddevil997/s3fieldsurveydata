// Read-through cache for GET requests so the surveyor screens keep working offline.
// Cached values are only what the server last said; nothing here is decided on the device.
import { useCallback, useEffect, useState } from 'react'
import { api, HttpError } from '../../lib/api'

const key = (path: string) => `fs.cache.${path}`

export function readCache<T>(path: string): T | undefined {
  const raw = localStorage.getItem(key(path))
  if (!raw) return undefined
  try { return JSON.parse(raw) as T } catch { return undefined }
}
export const writeCache = (path: string, value: unknown) => {
  try { localStorage.setItem(key(path), JSON.stringify(value)) } catch { /* storage full: skip cache */ }
}
export const dropCache = (path: string) => localStorage.removeItem(key(path))

/** Fetch `path`, falling back to the cached copy when offline. 404 clears the cache. */
export async function cachedGet<T>(path: string): Promise<{ data: T | undefined; stale: boolean; error?: HttpError }> {
  try {
    const data = await api<T>(path)
    writeCache(path, data)
    return { data, stale: false }
  } catch (e) {
    if (e instanceof HttpError && e.status !== 0 && e.error.code !== 'network') {
      if (e.status === 404) dropCache(path)
      return { data: e.status === 404 ? undefined : readCache<T>(path), stale: e.status !== 404, error: e }
    }
    return { data: readCache<T>(path), stale: true }
  }
}

export function useCached<T>(path: string | null) {
  const [state, setState] = useState<{ data: T | undefined; stale: boolean; loading: boolean; error?: HttpError }>(
    () => ({ data: path ? readCache<T>(path) : undefined, stale: true, loading: !!path }),
  )
  const reload = useCallback(async () => {
    if (!path) return
    const r = await cachedGet<T>(path)
    setState({ ...r, loading: false })
  }, [path])
  useEffect(() => { void reload() }, [reload])
  return { ...state, reload }
}

export type ClientConfig = {
  location_interval_seconds: number
  live_position_refresh_seconds: number
  auto_checkout_hour_local: number
  timezone: string
  max_upload_bytes: number
  recording_max_upload_bytes: number
  upload_chunk_bytes: number
  languages: string[]
}

export type Project = { id: string; name: string; brief?: string; target_audience?: string; goals?: string; target_count?: number; respondent_fields: string[]; status: string }
export type WorkDay = { id: string; day: string; checked_in_at: string; check_in_location: unknown; checked_out_at: string | null; auto_closed: boolean }
