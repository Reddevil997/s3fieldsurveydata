// How an admin connects their own Claude app. The connector address comes from the server's
// OAuth metadata, so it always matches what the server will accept.
import { useEffect, useState } from 'react'
import { useSession } from '../../lib/session'
import { useAT } from '../../i18n/admin'

type Meta = { resource: string; authorization_servers?: string[] }

export default function ConnectClaude() {
  const t = useAT()
  const { me } = useSession()
  const [meta, setMeta] = useState<Meta | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    fetch('/.well-known/oauth-protected-resource/mcp')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setMeta)
      .catch((e) => setError(e.message))
  }, [])
  const url = meta?.resource ?? ''
  const secure = url.startsWith('https://')

  return (
    <>
      <h2>{t('connect_claude')}</h2>
      <div className="card">
        <p>Connect your own Claude app to Field Survey. Claude then reads projects, documents and survey results,
          drafts questionnaires and writes respondent impressions as <b>you</b>, with your permissions. It cannot approve,
          submit or delete anything: you approve its drafts under <b>Approvals</b>.</p>
        <label>Connector URL
          <div className="row">
            <code className="secret">{url || '…'}</code>
            {url && <button className="small secondary" onClick={() => navigator.clipboard?.writeText(url)}>{t('copy')}</button>}
          </div>
        </label>
        {error && <p className="error">Could not read the connector address from the server ({error}).</p>}
        {url && !secure && (
          <p className="error">This server is not on HTTPS yet. Claude only connects to https:// addresses, so ask whoever runs the
            server to set a domain (FS_DOMAIN and FS_PUBLIC_BASE_URL) first.</p>
        )}
      </div>
      <div className="card">
        <h3>Steps (once per person)</h3>
        <ol className="steps">
          <li>Open Claude (claude.ai, desktop or mobile app) and go to <b>Settings → Connectors</b>.</li>
          <li>Choose <b>Add custom connector</b>. On a Team or Enterprise plan an owner may need to add it once for the
            organisation first; everyone else then just clicks <b>Connect</b>.</li>
          <li>Name: <code>Field Survey</code>. URL: the connector URL above. Leave the advanced OAuth fields empty.</li>
          <li>Click <b>Connect</b>. A Field Survey sign-in page opens: sign in as <b>{me?.user.username}</b> with your app password.</li>
          <li>In a chat, turn the connector on from the tools menu and ask, for example:
            <ul>
              <li>"Who am I connected as in Field Survey?"</li>
              <li>"Draft a questionnaire for project X based on its brief and documents."</li>
              <li>"Summarise today's surveys and the surveyors' Field Insights."</li>
            </ul>
          </li>
        </ol>
        <p className="muted">Access refreshes automatically for 30 days, then click Connect again. Deactivating an account cuts
          its connector off immediately. Every Claude action is in the audit log with via = mcp.</p>
      </div>
    </>
  )
}
