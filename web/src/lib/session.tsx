import { pendingCount } from './outbox'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, getToken, HttpError, setToken } from './api'

export type User = { id: string; username: string; full_name: string; role: 'superroot' | 'admin' | 'assistant_admin' | 'surveyor'; must_change_password: boolean; preferred_language: 'en' | 'hi' | 'te' }
type Me = { user: User; allowed_actions: string[] }
type Ctx = { me: Me | null; loading: boolean; can: (a: string) => boolean; login: (u: string, p: string) => Promise<void>; logout: () => Promise<void>; refresh: () => Promise<void> }

const ME_KEY = 'fs.me'
const SessionCtx = createContext<Ctx>(null!)
export const useSession = () => useContext(SessionCtx)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(true)
  const refresh = async () => {
    if (!getToken()) { setMe(null); setLoading(false); return }
    try { const m = await api<Me>('/auth/me'); localStorage.setItem(ME_KEY, JSON.stringify(m)); setMe(m) } catch (e) {
      // Offline (or server unreachable): keep the last known session so field work continues.
      // Only a real auth answer from the server signs the user out.
      const cached = localStorage.getItem(ME_KEY)
      if (e instanceof HttpError && e.status === 401) { localStorage.removeItem(ME_KEY); setMe(null) }
      else setMe(cached ? JSON.parse(cached) : null)
    } finally { setLoading(false) }
  }
  useEffect(() => { refresh() }, [])
  const login = async (username: string, password: string) => {
    const r = await api<{ token: string } & Me>('/auth/login', { method: 'POST', json: { username, password } })
    const m = { user: r.user, allowed_actions: r.allowed_actions }
    setToken(r.token); localStorage.setItem(ME_KEY, JSON.stringify(m)); setMe(m)
  }
  const logout = async () => {
    const waiting = await pendingCount()
    if (waiting > 0 && !window.confirm(`${waiting} item(s) are not synced yet. They stay on this phone and upload when you log in again. Log out anyway?`)) return
    try { await api('/auth/logout', { method: 'POST' }) } finally { setToken(null); localStorage.removeItem(ME_KEY); setMe(null) } }
  // `can` only shows or hides UI; the server enforces every permission.
  const can = (a: string) => !!me?.allowed_actions.includes(a)
  return <SessionCtx.Provider value={{ me, loading, can, login, logout, refresh }}>{children}</SessionCtx.Provider>
}
