import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, getToken, setToken } from './api'

export type User = { id: string; username: string; full_name: string; role: 'superroot' | 'admin' | 'assistant_admin' | 'surveyor'; must_change_password: boolean; preferred_language: 'en' | 'hi' | 'te' }
type Me = { user: User; allowed_actions: string[] }
type Ctx = { me: Me | null; loading: boolean; can: (a: string) => boolean; login: (u: string, p: string) => Promise<void>; logout: () => Promise<void>; refresh: () => Promise<void> }

const SessionCtx = createContext<Ctx>(null!)
export const useSession = () => useContext(SessionCtx)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [loading, setLoading] = useState(true)
  const refresh = async () => {
    if (!getToken()) { setMe(null); setLoading(false); return }
    try { setMe(await api<Me>('/auth/me')) } catch { setMe(null) } finally { setLoading(false) }
  }
  useEffect(() => { refresh() }, [])
  const login = async (username: string, password: string) => {
    const r = await api<{ token: string } & Me>('/auth/login', { method: 'POST', json: { username, password } })
    setToken(r.token); setMe({ user: r.user, allowed_actions: r.allowed_actions })
  }
  const logout = async () => { try { await api('/auth/logout', { method: 'POST' }) } finally { setToken(null); setMe(null) } }
  // `can` only shows or hides UI; the server enforces every permission.
  const can = (a: string) => !!me?.allowed_actions.includes(a)
  return <SessionCtx.Provider value={{ me, loading, can, login, logout, refresh }}>{children}</SessionCtx.Provider>
}
