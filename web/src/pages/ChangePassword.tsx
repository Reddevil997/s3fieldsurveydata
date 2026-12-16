// Change your own password. Shown on its own when the server says `must_change_password`
// (new accounts and admin resets); the server checks the current password and the strength rules.
import { useState } from 'react'
import { api, HttpError } from '../lib/api'
import { useSession } from '../lib/session'
import { useT } from '../i18n'

export default function ChangePassword({ forced, onDone }: { forced?: boolean; onDone?: () => void }) {
  const t = useT()
  const { refresh } = useSession()
  const [f, setF] = useState({ current: '', next: '', again: '' })
  const [error, setError] = useState<string[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (f.next !== f.again) { setError([t('passwords_differ')]); return }
    setBusy(true); setError(null)
    try {
      await api('/auth/change-password', { method: 'POST', json: { current_password: f.current, new_password: f.next } })
      setDone(true); setF({ current: '', next: '', again: '' })
      await refresh()
      onDone?.()
    } catch (err) {
      if (err instanceof HttpError) setError([err.error.message, ...err.error.details.map((d) => d.issue)])
      else setError([(err as Error).message])
    } finally { setBusy(false) }
  }

  return (
    <form className="card narrow" onSubmit={submit}>
      <h2>{t('change_password')}</h2>
      {forced && <p>{t('must_change_intro')}</p>}
      <label>{t('current_password')}<input type="password" autoComplete="current-password" required value={f.current} onChange={set('current')} /></label>
      <label>{t('new_password')}<input type="password" autoComplete="new-password" required value={f.next} onChange={set('next')} /></label>
      <label>{t('confirm_password')}<input type="password" autoComplete="new-password" required value={f.again} onChange={set('again')} /></label>
      {error && <div className="error" role="alert">{error.filter(Boolean).map((x, i) => <div key={i}>{x}</div>)}</div>}
      {done && !forced && <p className="ok-text">{t('password_changed')}</p>}
      <button type="submit" disabled={busy}>{t('change_password')}</button>
    </form>
  )
}
