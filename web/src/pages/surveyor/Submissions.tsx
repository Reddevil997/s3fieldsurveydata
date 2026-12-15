import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Page } from '../../lib/api'
import { discardItem, retryItem, type OutboxItem } from '../../lib/outbox'
import { mySurveys } from '../../components/surveyor/mine'
import { useOutbox } from '../../components/surveyor/useOutbox'
import { fmtTime, useST, type SKey } from '../../components/surveyor/strings'

type Receipt = { client_id: string; item_type: string; status: string; server_id: string | null; error: { code?: string; message?: string } | null; created_at: string }

const errText = (e: unknown) => {
  if (!e || typeof e !== 'object') return ''
  const x = e as { message?: string; details?: { field: string | null; issue: string }[] }
  const d = (x.details ?? []).map((i) => (i.field ? `${i.field}: ${i.issue}` : i.issue)).join('; ')
  return [x.message, d].filter(Boolean).join(' — ')
}

const kindLabel: Record<string, SKey> = { survey: 'submissions', insight: 'insights', recording: 'recording', upload: 'attach', location_batch: 'location_ok', 'work_day.check_in': 'start_day', 'work_day.check_out': 'end_day' }

export default function Submissions() {
  const t = useST()
  const outbox = useOutbox()
  const [receipts, setReceipts] = useState<Receipt[]>([])
  const surveys = mySurveys()

  useEffect(() => {
    if (!outbox.online) return
    api<Page<Receipt> | Receipt[]>('/sync/receipts?status=rejected&limit=50')
      .then((r) => setReceipts(Array.isArray(r) ? r : r.items))
      .catch(() => { /* offline or not available yet */ })
  }, [outbox.online, outbox.lastSync])

  const byId = new Map(outbox.items.map((i) => [i.client_id, i]))
  const statusOf = (cid: string): 'pending' | 'rejected' | 'synced' => {
    const it = byId.get(cid)
    if (it) return it.status
    return 'synced'
  }
  const localRejected = new Set(outbox.rejected.map((r) => r.client_id))
  const serverOnly = receipts.filter((r) => !localRejected.has(r.client_id))

  return (
    <>
      {outbox.rejected.length > 0 && (
        <section className="card">
          <h2 className="bad">{t('rejected')}</h2>
          <ul className="list">
            {outbox.rejected.map((it: OutboxItem) => (
              <li key={it.client_id}>
                <div>
                  <b>{t(kindLabel[it.kind] ?? 'submissions')}</b>{typeof it.meta?.project_name === 'string' && it.meta.project_name && <> · {it.meta.project_name}</>}
                  <span className="muted"> · {fmtTime(it.created_at)}</span>
                  <p className="error">{errText(it.error)}</p>
                </div>
                <div className="row">
                  <button className="secondary small" onClick={() => void retryItem(it.client_id)}>{t('retry')}</button>
                  <button className="secondary small" onClick={() => { if (confirm(t('confirm_discard'))) void discardItem(it.client_id) }}>{t('discard')}</button>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="card">
        <h2>{t('submissions')}</h2>
        {surveys.length === 0 && <p>{t('no_submissions')}</p>}
        <ul className="list">
          {surveys.map((s) => {
            const st = statusOf(s.client_id)
            const recSt = s.recording_upload_id ? statusOf(s.recording_upload_id) : null
            return (
              <li key={s.client_id}>
                <div>
                  <b>{s.project_name}</b>{s.respondent_label && <> · {s.respondent_label}</>}
                  <br /><span className="muted">{fmtTime(s.submitted_at)}</span>
                  <br /><span className={`pill ${st}`}>{t(`status_${st}` as SKey)}</span>
                  {recSt && <span className={`pill ${recSt}`}>{t('recording')}: {t(`status_${recSt}` as SKey)}</span>}
                </div>
                <Link className="button secondary" to={`/field/surveys/${s.client_id}/insights`}>{t('insights')}</Link>
              </li>
            )
          })}
        </ul>
      </section>

      {serverOnly.length > 0 && (
        <section className="card">
          <h2>{t('server_rejections')}</h2>
          <ul className="list">
            {serverOnly.map((r) => (
              <li key={r.client_id}><div><b>{r.item_type}</b> <span className="muted">· {fmtTime(r.created_at)}</span><p className="error">{errText(r.error)}</p></div></li>
            ))}
          </ul>
        </section>
      )}
    </>
  )
}
