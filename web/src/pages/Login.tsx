import { useState } from 'react'
import { useSession } from '../lib/session'
import { HttpError } from '../lib/api'
import { useT } from '../i18n'

export default function Login() {
  const { login } = useSession()
  const t = useT()
  const [u, setU] = useState(''); const [p, setP] = useState(''); const [err, setErr] = useState('')
  return (
    <form className="card narrow" onSubmit={async (e) => { e.preventDefault(); setErr(''); try { await login(u, p) } catch (x) { setErr(x instanceof HttpError ? x.message : 'Network error') } }}>
      <h1>{t('app')}</h1>
      <label>{t('username')}<input value={u} onChange={(e) => setU(e.target.value)} autoCapitalize="none" /></label>
      <label>{t('password')}<input type="password" value={p} onChange={(e) => setP(e.target.value)} /></label>
      {err && <p className="error">{err}</p>}
      <button type="submit">{t('login')}</button>
    </form>
  )
}
