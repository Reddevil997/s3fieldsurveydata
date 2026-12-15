// Thin HTTP client. The backend owns every business decision; this file only transports.
export type ApiError = { code: string; message: string; details: { field: string | null; issue: string }[]; request_id: string }

export class HttpError extends Error {
  status: number
  error: ApiError
  constructor(status: number, error: ApiError) { super(error.message); this.status = status; this.error = error }
}

const TOKEN_KEY = 'fs.token'
export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (t: string | null) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY))

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let body = init.body
  if (init.json !== undefined) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(init.json) }
  const res = await fetch(`/v1${path}`, { ...init, headers, body })
  if (res.status === 204) return undefined as T
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    if (res.status === 401 && token) setToken(null)
    throw new HttpError(res.status, data.error ?? { code: 'network', message: res.statusText, details: [], request_id: '' })
  }
  return data as T
}

export type Page<T> = { items: T[]; next_cursor: string | null }
