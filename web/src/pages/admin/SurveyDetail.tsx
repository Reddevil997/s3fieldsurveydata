import { useEffect, useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api, type Page } from '../../lib/api'
import { useSession } from '../../lib/session'
import { useAT } from '../../i18n/admin'
import { asItems, fmtTime, newClientId, openFile, useAction, useGet } from '../../components/admin/hooks'
import { Badge, Empty, ErrorBox, Loading } from '../../components/admin/ui'
import type { Impression, InsightEntry, Revision, Lang, Question, QuestionnaireVersion, Recording, SurveyDetail as S } from '../../components/admin/types'

export default function SurveyDetail() {
  const { id } = useParams<{ id: string }>()
  const t = useAT()
  const { can } = useSession()
  const nav = useNavigate()
  const survey = useGet<S>(`/surveys/${id}`)
  const s = survey.data
  const version = useGet<QuestionnaireVersion>(s ? `/questionnaire-versions/${s.questionnaire_version_id}` : null)
  const act = useAction()
  return (
    <>
      <p><Link to="/admin/surveys">← {t('surveys')}</Link></p>
      <ErrorBox error={survey.error || act.error} />
      <Loading on={survey.loading && !s} />
      {s && (
        <>
          <div className="card">
            <div className="row">
              <h2 style={{ margin: 0 }}>{t('respondent')} {s.respondent_code}</h2>
              {s.flags.map((f) => <Badge key={f} tone="warn">{f}</Badge>)}
              {can('data.delete') && <button className="small danger" style={{ marginLeft: 'auto' }} disabled={act.busy} onClick={async () => {
                if (confirm(t('confirm_delete')) && await act.run(() => api(`/surveys/${s.id}`, { method: 'DELETE' }))) nav('/admin/surveys')
              }}>{t('delete')}</button>}
            </div>
            <p>
              <b>{t('surveyor')}:</b> {s.surveyor.full_name} · <b>{t('submitted')}:</b> {fmtTime(s.submitted_at)} · <b>{t('language')}:</b> {s.language} ·{' '}
              <b>{t('location')}:</b> {s.location ? <a href={`https://www.openstreetmap.org/?mlat=${s.location.lat}&mlon=${s.location.lng}#map=17/${s.location.lat}/${s.location.lng}`} target="_blank" rel="noreferrer">{s.location.lat.toFixed(5)}, {s.location.lng.toFixed(5)}</a> : t('no_location')}
            </p>
            {s.respondent_profile && Object.keys(s.respondent_profile).length > 0 && (
              <table><tbody>{Object.entries(s.respondent_profile).map(([k, v]) => <tr key={k}><th>{k}</th><td>{String(v ?? '')}</td></tr>)}</tbody></table>
            )}
          </div>
          <Answers answers={s.answers} version={version.data} lang={s.language as Lang} />
          <Recordings surveyId={s.id} initial={s.recordings} />
          <Insights surveyId={s.id} />
          <Impressions surveyId={s.id} />
        </>
      )}
    </>
  )
}

function Answers({ answers, version, lang }: { answers: Record<string, unknown>; version: QuestionnaireVersion | null; lang: Lang }) {
  const t = useAT()
  const label = (x: { en: string; te?: string; hi?: string }) => x[lang] && lang !== 'en' ? `${x.en} / ${x[lang]}` : x.en
  const show = (q: Question | undefined, v: unknown) => {
    const opt = (val: unknown) => { const o = q?.options?.find((x) => x.value === val); return o ? label(o.label) : String(val) }
    if (Array.isArray(v)) return v.map(opt).join(', ')
    if (q?.options) return opt(v)
    return v === null || v === undefined ? '' : String(v)
  }
  const questions = version?.definition.sections.flatMap((s) => s.questions) ?? []
  const known = new Set(questions.map((q) => q.key))
  return (
    <div className="card">
      <h3>{t('answers')} {version && <span className="muted">v{version.version}</span>}</h3>
      <table><tbody>
        {questions.filter((q) => q.key in answers).map((q) => <tr key={q.key}><th style={{ width: '40%' }}>{label(q.text)}</th><td>{show(q, answers[q.key])}</td></tr>)}
        {Object.keys(answers).filter((k) => !known.has(k)).map((k) => <tr key={k}><th>{k}</th><td>{show(undefined, answers[k])}</td></tr>)}
      </tbody></table>
    </div>
  )
}

/** Audio player that asks the server for a short-lived link first. */
function Audio({ fileId }: { fileId: string }) {
  const [src, setSrc] = useState<string | null>(null)
  const [err, setErr] = useState<Error | null>(null)
  useEffect(() => {
    let live = true
    api<{ url: string }>(`/files/${fileId}/url`).then((r) => { if (live) setSrc(r.url) }).catch((e) => { if (live) setErr(e) })
    return () => { live = false }
  }, [fileId])
  if (err) return <ErrorBox error={err} />
  return src ? <audio controls preload="none" src={src} style={{ width: '100%' }} /> : null
}

function Recordings({ surveyId, initial }: { surveyId: string; initial: Recording[] }) {
  const t = useAT()
  const { can } = useSession()
  const list = useGet<Recording[] | Page<Recording>>(`/surveys/${surveyId}/recordings`)
  const items = list.data ? asItems(list.data) : initial
  const act = useAction()
  if (!items?.length) return null
  return (
    <div className="card">
      <h3>{t('recordings')}</h3>
      <ErrorBox error={act.error} />
      {items.map((r) => (
        <div key={r.id} className="entry">
          <Audio fileId={r.file_id} />
          {r.duration_seconds != null && <span className="muted">{Math.round(r.duration_seconds)} s · </span>}
          {r.transcript && <Badge tone={r.transcript.status === 'done' || r.transcript.status === 'completed' ? 'ok' : r.transcript.status === 'failed' ? 'bad' : 'warn'}>{t('transcript')}: {r.transcript.status}</Badge>}
          {r.transcript?.language && <Badge>{r.transcript.language}</Badge>}
          {r.transcript?.id && r.transcript.status === 'failed' && can('surveys.view_all') && (
            <button className="small secondary" disabled={act.busy} onClick={async () => {
              if (await act.run(() => api(`/transcripts/${r.transcript!.id}/retry`, { method: 'POST' }))) list.reload()
            }}>{t('retry')}</button>
          )}
          {r.transcript?.error && <p className="error">{r.transcript.error}</p>}
          {r.transcript?.text && <pre>{r.transcript.text}</pre>}
        </div>
      ))}
    </div>
  )
}

function Insights({ surveyId }: { surveyId: string }) {
  const t = useAT()
  const { me } = useSession()
  const list = useGet<InsightEntry[] | Page<InsightEntry>>(`/surveys/${surveyId}/insights`)
  const items = asItems(list.data)
  const [replyTo, setReplyTo] = useState<string | null>(null)
  const [text, setText] = useState('')
  const [revisionsOf, setRevisionsOf] = useState<string | null>(null)
  const act = useAction()
  const send = async (parent_id: string) => {
    if (!text.trim()) return
    const body = { client_id: newClientId(), kind: 'chat', text, parent_id, attachments: [] }
    if (await act.run(() => api(`/surveys/${surveyId}/insights`, { method: 'POST', json: body }))) { setText(''); setReplyTo(null); list.reload() }
  }
  const children = (pid: string | null) => items.filter((e) => (e.parent_id ?? null) === pid)
  const known = new Set(items.map((e) => e.id))
  const roots = items.filter((e) => !e.parent_id || !known.has(e.parent_id))
  // Plain render functions (not components) so the textarea keeps focus while typing.
  const composer = (parent: string) => (
    <form className="row" onSubmit={(e) => { e.preventDefault(); send(parent) }}>
      <label style={{ flex: 1 }}><textarea rows={2} value={text} placeholder={t('write_reply')} onChange={(e) => setText(e.target.value)} autoFocus={!!parent} /></label>
      <button type="submit" disabled={act.busy}>{t('send')}</button>
    </form>
  )
  const entry = (e: InsightEntry): ReactNode => (
    <div className="entry" key={e.id}>
      <div><b>{e.author.full_name}</b> <span className="muted">{e.author.role.replace(/_/g, ' ')} · {fmtTime(e.created_at)}</span>{' '}
        <Badge>{e.kind}</Badge>{e.revision > 1 && <a href="#" onClick={(x) => { x.preventDefault(); setRevisionsOf(revisionsOf === e.id ? null : e.id) }}><Badge tone="warn">{t('revisions')}: {e.revision}</Badge></a>}
      </div>
      {e.audio_file_id && <Audio fileId={e.audio_file_id} />}
      {e.deleted && <p className="muted"><i>{t('deleted_entry')}</i></p>}
      {e.text && <p style={{ whiteSpace: 'pre-wrap', margin: '.25rem 0' }}>{e.text}</p>}
      {e.kind === 'voice' && (e.transcript?.text
        ? <pre>{e.transcript.text}</pre>
        : (e.transcript?.status ?? e.transcript_status) && <span className="muted">{t('transcript')}: {e.transcript?.status ?? e.transcript_status}</span>)}
      {e.attachments.length > 0 && (
        <div>{t('attachments')}: {e.attachments.map((a) => (
          <a key={a.id} href="#" style={{ marginRight: '.5rem' }} onClick={(x) => { x.preventDefault(); act.run(() => openFile(a.file_id)) }}>{a.filename}{a.caption ? ` (${a.caption})` : ''}</a>
        ))}</div>
      )}
      {revisionsOf === e.id && <Revisions id={e.id} />}
      {!e.deleted && <button className="small secondary" onClick={() => { setReplyTo(replyTo === e.id ? null : e.id); setText('') }}>{t('reply')}</button>}
      {!e.deleted && e.author.id === me?.user.id && (
        <button className="small secondary" onClick={async () => {
          const nt = prompt(t('edit'), e.text ?? ''); if (nt === null || nt === e.text) return
          if (await act.run(() => api(`/insights/${e.id}`, { method: 'PATCH', json: { text: nt } }))) list.reload()
        }}>{t('edit')}</button>
      )}
      {!e.deleted && <button className="small danger" onClick={async () => {
        if (confirm(t('confirm_delete')) && await act.run(() => api(`/insights/${e.id}`, { method: 'DELETE' }))) list.reload()
      }}>{t('delete')}</button>}
      {replyTo === e.id && composer(e.id)}
      {children(e.id).length > 0 && <div className="thread">{children(e.id).map(entry)}</div>}
    </div>
  )
  return (
    <div className="card">
      <h3>{t('insights')}</h3>
      <ErrorBox error={list.error || act.error} />
      <Empty show={!list.loading && !list.error && items.length === 0} />
      {roots.map(entry)}
      {items.length > 0 && <p className="muted">{t('admins_reply_only')}</p>}
    </div>
  )
}

function Revisions({ id }: { id: string }) {
  const t = useAT()
  const r = useGet<Revision[] | Page<Revision>>(`/insights/${id}/revisions`)
  const items = asItems(r.data)
  return (
    <div className="thread">
      <b className="muted">{t('revisions')}</b>
      <ErrorBox error={r.error} />
      {items.map((x, i) => <div key={i} className="muted">#{x.revision ?? i + 1} {x.edited_by?.full_name} {fmtTime(x.edited_at)}: {x.text}</div>)}
    </div>
  )
}

function Impressions({ surveyId }: { surveyId: string }) {
  const t = useAT()
  const list = useGet<Impression[] | Page<Impression>>(`/impressions?survey_id=${surveyId}`)
  const items = asItems(list.data)
  const act = useAction()
  return (
    <div className="card">
      <h3>{t('impressions')}</h3>
      <ErrorBox error={list.error || act.error} />
      <Empty show={!list.loading && !list.error && items.length === 0} />
      {items.map((m) => (
        <div key={m.id} className="entry">
          <div><Badge>{m.scope}</Badge>{m.reviewed_at ? <Badge tone="ok">{t('reviewed')} {m.reviewed_by?.full_name} {fmtTime(m.reviewed_at)}</Badge> : (
            <button className="small" disabled={act.busy} onClick={async () => { if (await act.run(() => api(`/impressions/${m.id}/review`, { method: 'POST' }))) list.reload() }}>{t('mark_reviewed')}</button>
          )} <span className="muted">{m.created_by?.full_name}{m.via ? ` · ${m.via}` : ''} · {fmtTime(m.created_at)}</span></div>
          <p style={{ whiteSpace: 'pre-wrap' }}>{m.summary}</p>
          {m.structured != null && Object.keys(m.structured as object).length > 0 && <pre>{JSON.stringify(m.structured, null, 2)}</pre>}
        </div>
      ))}
    </div>
  )
}
