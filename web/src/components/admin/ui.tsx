// Presentation helpers shared by the admin screens.
import type { ReactNode } from 'react'
import { HttpError } from '../../lib/api'
import { useAT } from '../../i18n/admin'

export function ErrorBox({ error }: { error: Error | null | undefined }) {
  const t = useAT()
  if (!error) return null
  if (error instanceof HttpError) {
    const missing = error.status === 404 && error.error.code !== 'not_found'
    return (
      <div className="error" role="alert">
        {missing ? t('not_available') : error.error.message || error.message}
        {error.error.details?.length > 0 && (
          <ul>{error.error.details.map((d, i) => <li key={i}>{d.field ? `${d.field}: ` : ''}{d.issue}</li>)}</ul>
        )}
      </div>
    )
  }
  return <div className="error" role="alert">{error.message}</div>
}

export function Loading({ on }: { on: boolean }) {
  return on ? <p className="muted" aria-busy="true">…</p> : null
}

export function MoreButton({ hasMore, onClick, busy }: { hasMore: boolean; onClick: () => void; busy?: boolean }) {
  const t = useAT()
  if (!hasMore) return null
  return <button className="secondary" disabled={busy} onClick={onClick}>{t('more')}</button>
}

export function Empty({ show }: { show: boolean }) {
  const t = useAT()
  return show ? <p className="muted">{t('none')}</p> : null
}

export function Badge({ children, tone }: { children: ReactNode; tone?: 'ok' | 'warn' | 'bad' }) {
  return <span className={`badge ${tone ?? ''}`}>{children}</span>
}

export function Row({ children }: { children: ReactNode }) {
  return <div className="row">{children}</div>
}
