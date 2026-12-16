import { useState } from 'react'
import { api } from '../../lib/api'
import { useSession } from '../../lib/session'
import { useAT } from '../../i18n/admin'
import { fmtTime, qs, useAction, useGet, usePaged } from '../../components/admin/hooks'
import { Badge, Empty, ErrorBox, Loading, MoreButton } from '../../components/admin/ui'
import type { ClientConfig, Lang, Role, User } from '../../components/admin/types'

// Which allowed action lets the caller manage accounts of a role (UI hint only).
const MANAGE: Partial<Record<Role, string>> = {
  surveyor: 'users.manage_surveyors', assistant_admin: 'users.manage_assistant_admins', admin: 'users.manage_admins',
}
const ROLES: Role[] = ['superroot', 'admin', 'assistant_admin', 'surveyor']
const roleLabel = (r: string) => r.replace(/_/g, ' ')

export default function Users() {
  const t = useAT()
  const { can, me } = useSession()
  const [role, setRole] = useState(''); const [status, setStatus] = useState(''); const [q, setQ] = useState(''); const [query, setQuery] = useState('')
  const list = usePaged<User>(`/users${qs({ role, status, q: query })}`)
  const config = useGet<ClientConfig>('/config')
  const languages = (config.data?.languages ?? ['en']) as Lang[]
  const creatable = ROLES.filter((r) => MANAGE[r] && can(MANAGE[r]!))
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<string | null>(null)
  const [resetting, setResetting] = useState<User | null>(null)
  const [issued, setIssued] = useState<{ username: string; password: string } | null>(null)
  const act = useAction()

  const canManage = (u: User) => !!MANAGE[u.role] && can(MANAGE[u.role]!) && u.id !== me?.user.id
  const run = async (fn: () => Promise<unknown>) => { if (await act.run(fn)) list.reload() }

  return (
    <>
      <div className="row">
        <h2 style={{ margin: 0 }}>{t('users')}</h2>
        {creatable.length > 0 && <button onClick={() => { setCreating((x) => !x); setResetting(null) }}>{t('new_user')}</button>}
      </div>
      {issued && <IssuedPassword {...issued} onClose={() => setIssued(null)} />}
      {creating && <CreateUser roles={creatable} languages={languages} onDone={(username, password) => { setCreating(false); setIssued({ username, password }); list.reload() }} />}
      {resetting && <ResetPassword user={resetting} onCancel={() => setResetting(null)} onDone={(password) => { setIssued({ username: resetting.username, password }); setResetting(null); list.reload() }} />}
      <form className="row" onSubmit={(e) => { e.preventDefault(); setQuery(q) }}>
        <label>{t('role')}<select value={role} onChange={(e) => setRole(e.target.value)}><option value="">{t('all')}</option>{ROLES.map((r) => <option key={r} value={r}>{roleLabel(r)}</option>)}</select></label>
        <label>{t('status')}<select value={status} onChange={(e) => setStatus(e.target.value)}><option value="">{t('all')}</option><option value="active">active</option><option value="deactivated">deactivated</option></select></label>
        <label>{t('search')}<input value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <button type="submit">{t('search')}</button>
      </form>
      <ErrorBox error={list.error || act.error} />
      <div className="card table-wrap">
        <table>
          <thead><tr><th>{t('full_name')}</th><th>{t('username')}</th><th>{t('role')}</th><th>{t('phone')}</th><th>{t('status')}</th><th>{t('created')}</th><th>{t('actions')}</th></tr></thead>
          <tbody>
            {list.items.map((u) => (
              editing === u.id
                ? <EditUserRow key={u.id} user={u} languages={languages} onDone={() => { setEditing(null); list.reload() }} />
                : (
                  <tr key={u.id}>
                    <td>{u.full_name}{u.must_change_password && <> <Badge tone="warn">{t('must_change_password')}</Badge></>}</td>
                    <td>{u.username}</td><td>{roleLabel(u.role)}</td><td>{u.phone}</td>
                    <td><Badge tone={u.status === 'active' ? 'ok' : 'bad'}>{u.status}</Badge></td>
                    <td>{fmtTime(u.created_at)}</td>
                    <td>{canManage(u) && (
                      <>
                        <button className="small secondary" onClick={() => setEditing(u.id)}>{t('edit')}</button>
                        {u.status === 'active'
                          ? <button className="small secondary" disabled={act.busy} onClick={() => run(() => api(`/users/${u.id}/deactivate`, { method: 'POST' }))}>{t('deactivate')}</button>
                          : <button className="small secondary" disabled={act.busy} onClick={() => run(() => api(`/users/${u.id}/activate`, { method: 'POST' }))}>{t('activate')}</button>}
                        <button className="small secondary" onClick={() => { setResetting(u); setCreating(false) }}>{t('reset_password')}</button>
                        <button className="small danger" disabled={act.busy} onClick={() => { if (confirm(t('confirm_delete'))) run(() => api(`/users/${u.id}`, { method: 'DELETE' })) }}>{t('delete')}</button>
                      </>
                    )}</td>
                  </tr>
                )
            ))}
          </tbody>
        </table>
        <Empty show={!list.loading && list.items.length === 0} />
        <Loading on={list.loading} />
        <MoreButton hasMore={list.hasMore} onClick={list.more} busy={list.loading} />
      </div>
    </>
  )
}

/** A random temporary password suggestion (convenience only; the server checks the rules). */
function suggestPassword() {
  const letters = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ'
  const digits = '23456789'
  const pick = (set: string, n: number) => Array.from(crypto.getRandomValues(new Uint32Array(n)), (x) => set[x % set.length]).join('')
  return `${pick(letters, 6)}-${pick(digits, 4)}`
}

function IssuedPassword({ username, password, onClose }: { username: string; password: string; onClose: () => void }) {
  const t = useAT()
  return (
    <div className="card notice" role="status">
      <strong>{t('temp_password_for')} {username}</strong>
      <div className="row"><code className="secret">{password}</code>
        <button className="small secondary" onClick={() => navigator.clipboard?.writeText(password)}>{t('copy')}</button>
        <button className="small secondary" onClick={onClose}>{t('close')}</button></div>
      <p className="muted">{t('temp_password_hint')}</p>
    </div>
  )
}

function ResetPassword({ user, onCancel, onDone }: { user: User; onCancel: () => void; onDone: (password: string) => void }) {
  const t = useAT()
  const [pw, setPw] = useState(suggestPassword)
  const act = useAction()
  return (
    <form className="card" onSubmit={async (e) => {
      e.preventDefault()
      const r = await act.run(() => api(`/users/${user.id}/reset-password`, { method: 'POST', json: { new_password: pw } }))
      if (r) onDone(pw)
    }}>
      <h3>{t('reset_password')}: {user.full_name} ({user.username})</h3>
      <p className="muted">{t('reset_hint')}</p>
      <div className="row">
        <label>{t('new_password')}<input required type="text" autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} /></label>
        <button type="button" className="secondary" onClick={() => setPw(suggestPassword())}>{t('generate')}</button>
      </div>
      <ErrorBox error={act.error} />
      <div className="row">
        <button type="submit" disabled={act.busy}>{t('reset_password')}</button>
        <button type="button" className="secondary" onClick={onCancel}>{t('cancel')}</button>
      </div>
    </form>
  )
}

function CreateUser({ roles, languages, onDone }: { roles: Role[]; languages: Lang[]; onDone: (username: string, password: string) => void }) {
  const t = useAT()
  const [f, setF] = useState({ username: '', full_name: '', phone: '', role: roles[roles.length - 1], password: suggestPassword(), preferred_language: 'en' as Lang })
  const act = useAction()
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  return (
    <form className="card" onSubmit={async (e) => {
      e.preventDefault()
      const r = await act.run(() => api('/users', { method: 'POST', json: { ...f, phone: f.phone || null } }))
      if (r) onDone(f.username.trim().toLowerCase(), f.password)
    }}>
      <h3>{t('new_user')}</h3>
      <div className="row">
        <label>{t('username')}<input required value={f.username} onChange={set('username')} autoCapitalize="none" /></label>
        <label>{t('full_name')}<input required value={f.full_name} onChange={set('full_name')} /></label>
        <label>{t('phone')}<input value={f.phone} onChange={set('phone')} /></label>
        <label>{t('role')}<select value={f.role} onChange={set('role')}>{roles.map((r) => <option key={r} value={r}>{roleLabel(r)}</option>)}</select></label>
        <label>{t('language')}<select value={f.preferred_language} onChange={set('preferred_language')}>{languages.map((l) => <option key={l}>{l}</option>)}</select></label>
        <label>{t('temp_password')}<input required type="text" autoComplete="new-password" value={f.password} onChange={set('password')} /></label>
        <button type="button" className="secondary" onClick={() => setF({ ...f, password: suggestPassword() })}>{t('generate')}</button>
      </div>
      <p className="muted">{t('temp_password_hint')}</p>
      <ErrorBox error={act.error} />
      <button type="submit" disabled={act.busy}>{t('create')}</button>
    </form>
  )
}

function EditUserRow({ user, languages, onDone }: { user: User; languages: Lang[]; onDone: () => void }) {
  const t = useAT()
  const [f, setF] = useState({ full_name: user.full_name, phone: user.phone ?? '', preferred_language: user.preferred_language })
  const act = useAction()
  return (
    <tr>
      <td><input value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></td>
      <td>{user.username}</td><td>{roleLabel(user.role)}</td>
      <td><input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></td>
      <td colSpan={2}><select value={f.preferred_language} onChange={(e) => setF({ ...f, preferred_language: e.target.value as Lang })}>{languages.map((l) => <option key={l}>{l}</option>)}</select>
        <ErrorBox error={act.error} /></td>
      <td>
        <button className="small" disabled={act.busy} onClick={async () => {
          const r = await act.run(() => api(`/users/${user.id}`, { method: 'PATCH', json: { ...f, phone: f.phone || null } }))
          if (r) onDone()
        }}>{t('save')}</button>
        <button className="small secondary" onClick={onDone}>{t('cancel')}</button>
      </td>
    </tr>
  )
}
