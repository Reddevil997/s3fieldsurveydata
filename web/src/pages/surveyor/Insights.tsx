import { useCallback, useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { api, type Page } from '../../lib/api'
import { enqueue, newId, ref, type OutboxItem } from '../../lib/outbox'
import { Recorder, discardRecording, extensionFor, recordingSupported } from '../../lib/recorder'
import { FileTooLarge, queueFile } from '../../lib/uploader'
import { useSession } from '../../lib/session'
import { readCache, writeCache, type ClientConfig } from '../../components/surveyor/cache'
import { findMySurvey } from '../../components/surveyor/mine'
import { useOutbox } from '../../components/surveyor/useOutbox'
import { fmtTime, useST } from '../../components/surveyor/strings'

type Attachment = { id: string; file_id: string; filename: string; content_type: string; caption: string | null }
type Entry = {
  id: string; client_id: string | null; survey_id: string; author: { id: string; full_name: string; role: string }
  parent_id: string | null; kind: 'note' | 'voice' | 'chat'; text: string | null; audio_file_id: string | null
  transcript_status?: string | null; revision: number; attachments: Attachment[]; created_at: string; updated_at: string
  pending?: boolean
}
type PendingFile = { file: File; caption: string }

async function openFile(file_id: string) {
  const w = window.open('', '_blank')
  try {
    const { url } = await api<{ url: string }>(`/files/${file_id}/url`)
    if (w) w.location.href = url; else window.location.href = url
  } catch { w?.close() }
}

function AudioPlayer({ fileId, label }: { fileId: string; label: string }) {
  const [url, setUrl] = useState<string | null>(null)
  if (url) return <audio controls src={url} autoPlay />
  return <button className="secondary small" onClick={async () => { try { setUrl((await api<{ url: string }>(`/files/${fileId}/url`)).url) } catch { /* offline */ } }}>▶ {label}</button>
}

export default function Insights({ config }: { config?: ClientConfig }) {
  const { clientId = '' } = useParams()
  const t = useST()
  const { me } = useSession()
  const outbox = useOutbox()
  const survey = findMySurvey(clientId)
  // The URL carries the device client_id; once the survey synced, refs give its server id.
  const serverId = outbox.refs.get(clientId) ?? (survey ? null : clientId)
  const surveyRef = serverId ?? ref(clientId)
  const cacheKey = `/surveys/${serverId}/insights`
  const [entries, setEntries] = useState<Entry[]>(() => (serverId ? readCache<Entry[]>(cacheKey) ?? [] : []))

  const load = useCallback(async () => {
    if (!serverId || !navigator.onLine) return
    try {
      const r = await api<Entry[] | Page<Entry>>(`/surveys/${serverId}/insights?limit=200`)
      const list = Array.isArray(r) ? r : r.items
      setEntries(list); writeCache(cacheKey, list)
    } catch { /* keep the cached copy */ }
  }, [serverId, cacheKey])
  useEffect(() => { void load() }, [load, outbox.lastSync])

  // Entries and changes still waiting in the outbox for this survey.
  const mine = outbox.items.filter((i) => i.meta?.survey_client_id === clientId || i.meta?.survey_id === serverId)
  const uploadName = (fileRef: string) => String(outbox.items.find((u) => ref(u.client_id) === fileRef)?.meta?.filename ?? '…')
  const pendingNew: Entry[] = mine.filter((i) => i.kind === 'insight').map((i: OutboxItem) => {
    const b = i.body as { kind: Entry['kind']; text?: string; parent_id?: string; attachments: { client_id: string; file_id: string; caption?: string }[] }
    return {
      id: ref(i.client_id), client_id: i.client_id, survey_id: surveyRef, author: { id: me?.user.id ?? '', full_name: me?.user.full_name ?? '', role: 'surveyor' },
      parent_id: b.parent_id ?? null, kind: b.kind, text: b.text ?? null, audio_file_id: null, revision: 1,
      attachments: b.attachments.map((a) => ({ id: a.client_id, file_id: '', filename: uploadName(a.file_id), content_type: '', caption: a.caption ?? null })),
      created_at: new Date(i.created_at).toISOString(), updated_at: new Date(i.created_at).toISOString(), pending: true,
    }
  })
  const pendingEdits = new Map(mine.filter((i) => i.kind === 'insight.edit').map((i) => [String(i.meta?.entry_id), (i.body as { text: string }).text]))
  const pendingDeletes = new Set(mine.filter((i) => i.kind === 'insight.delete').map((i) => String(i.meta?.entry_id)))
  const confirmedClientIds = new Set(entries.map((e) => e.client_id).filter(Boolean))
  const all = [...entries, ...pendingNew.filter((p) => !confirmedClientIds.has(p.client_id))].filter((e) => !pendingDeletes.has(e.id))

  const top = all.filter((e) => !e.parent_id)
  const repliesOf = (id: string, cid: string | null) => all.filter((e) => e.parent_id === id || (cid && e.parent_id === ref(cid)))

  return (
    <>
      <section className="card">
        <h2>{t('insights')}</h2>
        {survey && <p className="muted">{survey.project_name}{survey.respondent_label && ` · ${survey.respondent_label}`} · {fmtTime(survey.submitted_at)}</p>}
        {!serverId && <p className="muted">{t('insights_wait')}</p>}
        <Composer surveyRef={surveyRef} clientId={clientId} serverId={serverId} config={config} />
      </section>
      <section className="card">
        {top.length === 0 && <p>{t('no_insights')}</p>}
        <ul className="thread">
          {top.map((e) => (
            <li key={e.id}>
              <EntryView e={e} editedText={pendingEdits.get(e.id)} canEdit={e.author.id === me?.user.id} clientId={clientId} serverId={serverId} config={config} />
              <ul className="replies">
                {repliesOf(e.id, e.client_id).map((r) => (
                  <li key={r.id}><EntryView e={r} editedText={pendingEdits.get(r.id)} canEdit={r.author.id === me?.user.id} clientId={clientId} serverId={serverId} config={config} /></li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}

function EntryView({ e, editedText, canEdit, clientId, serverId, config }: { e: Entry; editedText?: string; canEdit: boolean; clientId: string; serverId: string | null; config?: ClientConfig }) {
  const t = useST()
  const [editing, setEditing] = useState(false)
  const [replying, setReplying] = useState(false)
  const text = editedText ?? e.text ?? ''
  const [draft, setDraft] = useState(text)
  const meta = { survey_client_id: clientId, survey_id: serverId, entry_id: e.id }
  const isAdmin = e.author.role !== 'surveyor'

  return (
    <div className={`entry ${e.kind} ${isAdmin ? 'admin' : ''}`}>
      <div className="entry-head">
        <b>{e.author.full_name}</b>
        <span className="muted"> · {t(e.kind)} · {fmtTime(e.created_at)}{(e.revision > 1 || editedText !== undefined) && ` · ${t('edited')}`}</span>
        {(e.pending || editedText !== undefined) && <span className="pill pending">{t('pending_sync')}</span>}
      </div>
      {editing ? (
        <div className="stack">
          <textarea rows={3} value={draft} onChange={(x) => setDraft(x.target.value)} />
          <div className="row">
            <button className="small" disabled={!draft.trim()} onClick={async () => {
              await enqueue('insight.edit', `/insights/${e.id}`, { text: draft.trim() }, { method: 'PATCH', meta })
              setEditing(false)
            }}>{t('save')}</button>
            <button className="secondary small" onClick={() => { setDraft(text); setEditing(false) }}>{t('cancel')}</button>
          </div>
        </div>
      ) : text && <p className="entry-text">{text}</p>}
      {e.kind === 'voice' && e.audio_file_id && <AudioPlayer fileId={e.audio_file_id} label={t('voice')} />}
      {e.attachments.length > 0 && (
        <ul className="attachments">
          {e.attachments.map((a) => (
            <li key={a.id}>{a.file_id ? <button className="link" onClick={() => void openFile(a.file_id)}>📎 {a.filename}</button> : <span>📎 {a.filename}</span>}{a.caption && <span className="muted"> — {a.caption}</span>}</li>
          ))}
        </ul>
      )}
      {!editing && (
        <div className="row entry-actions">
          {!e.parent_id && <button className="link" onClick={() => setReplying(!replying)}>{t('reply')}</button>}
          {canEdit && e.kind !== 'voice' && <button className="link" onClick={() => { setDraft(text); setEditing(true) }}>{t('edit')}</button>}
          {canEdit && !e.pending && <button className="link" onClick={async () => {
            if (confirm(t('confirm_delete'))) await enqueue('insight.delete', `/insights/${e.id}`, null, { method: 'DELETE', meta })
          }}>{t('delete')}</button>}
          {canEdit && <AddAttachments entryId={e.id} meta={meta} config={config} />}
        </div>
      )}
      {replying && <Composer surveyRef={serverId ?? ref(clientId)} clientId={clientId} serverId={serverId} parentId={e.id} config={config} onDone={() => setReplying(false)} compact />}
    </div>
  )
}

function AddAttachments({ entryId, meta, config }: { entryId: string; meta: Record<string, unknown>; config?: ClientConfig }) {
  const t = useST()
  const input = useRef<HTMLInputElement>(null)
  const [err, setErr] = useState('')
  return (
    <>
      <button className="link" onClick={() => input.current?.click()}>📎</button>
      <input ref={input} type="file" multiple hidden onChange={async (ev) => {
        setErr('')
        for (const f of Array.from(ev.target.files ?? [])) {
          try {
            const q = await queueFile(f, f.name, 'attachment', config?.max_upload_bytes, meta)
            await enqueue('insight.attachment', `/insights/${entryId}/attachments`, { client_id: newId(), file_id: q.file_ref }, { meta })
          } catch (e) { setErr(e instanceof FileTooLarge ? `${t('file_too_large')}: ${e.filename}` : String(e)) }
        }
        ev.target.value = ''
      }} />
      {err && <span className="error">{err}</span>}
    </>
  )
}

function Composer({ surveyRef, clientId, serverId, parentId, config, onDone, compact }: {
  surveyRef: string; clientId: string; serverId: string | null; parentId?: string; config?: ClientConfig; onDone?: () => void; compact?: boolean
}) {
  const t = useST()
  const [kind, setKind] = useState<'note' | 'chat' | 'voice'>(parentId ? 'chat' : 'note')
  const [text, setText] = useState('')
  const [files, setFiles] = useState<PendingFile[]>([])
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const rec = useRef<Recorder | null>(null)
  const [recording, setRecording] = useState(false)
  const meta = { survey_client_id: clientId, survey_id: serverId }

  useEffect(() => () => { if (rec.current?.recording) void rec.current.cancel() }, [])

  const send = async (audio?: { blob: Blob; mime: string; rec_id: string }) => {
    setErr(''); setBusy(true)
    try {
      const atts = []
      for (const pf of files) {
        const q = await queueFile(pf.file, pf.file.name, 'attachment', config?.max_upload_bytes, meta)
        atts.push({ client_id: newId(), file_id: q.file_ref, ...(pf.caption.trim() ? { caption: pf.caption.trim() } : {}) })
      }
      let audio_file_id: string | undefined
      if (audio) {
        const q = await queueFile(audio.blob, `voice-note-${Date.now()}.${extensionFor(audio.mime)}`, 'voice_note', config?.max_upload_bytes, meta)
        audio_file_id = q.file_ref
        await discardRecording(audio.rec_id)
      }
      await enqueue('insight', `/surveys/${surveyRef}/insights`, {
        client_id: newId(), kind: audio ? 'voice' : kind, ...(text.trim() ? { text: text.trim() } : {}),
        ...(audio_file_id ? { audio_file_id } : {}), ...(parentId ? { parent_id: parentId } : {}), attachments: atts,
      }, { meta })
      setText(''); setFiles([]); onDone?.()
    } catch (e) {
      setErr(e instanceof FileTooLarge ? `${t('file_too_large')}: ${e.filename}` : e instanceof Error ? e.message : String(e))
    } finally { setBusy(false) }
  }

  const toggleVoice = async () => {
    setErr('')
    if (!recording) {
      try { const r = new Recorder(); await r.start(); rec.current = r; setRecording(true) } catch { setErr(t('mic_denied')) }
      return
    }
    const r = rec.current; rec.current = null; setRecording(false)
    if (r) { const out = await r.stop(); if (out.blob.size > 0) await send({ blob: out.blob, mime: out.mime, rec_id: out.rec_id }) }
  }

  return (
    <div className={`composer ${compact ? 'compact' : ''}`}>
      {!parentId && (
        <div className="seg">
          {(['note', 'chat', 'voice'] as const).map((k) => (
            <button key={k} type="button" className={kind === k ? '' : 'secondary'} onClick={() => setKind(k)}>{t(k)}</button>
          ))}
        </div>
      )}
      {kind === 'voice' && !parentId ? (
        recordingSupported() ? (
          <button className={recording ? 'danger' : ''} disabled={busy} onClick={toggleVoice}>{recording ? `■ ${t('stop_recording')}` : `● ${t('record_voice')}`}</button>
        ) : <p className="error">{t('mic_denied')}</p>
      ) : (
        <textarea rows={kind === 'note' ? 4 : 2} placeholder={kind === 'note' ? t('write_note') : t('write_chat')} value={text} onChange={(e) => setText(e.target.value)} />
      )}
      {kind !== 'voice' && (
        <>
          {files.map((pf, i) => (
            <div key={i} className="row file-row">
              <span>📎 {pf.file.name}</span>
              <input placeholder={t('caption')} value={pf.caption} onChange={(e) => setFiles(files.map((x, j) => (j === i ? { ...x, caption: e.target.value } : x)))} />
              <button className="link" onClick={() => setFiles(files.filter((_, j) => j !== i))}>✕</button>
            </div>
          ))}
          <div className="row">
            <label className="button secondary small filepick">
              📎 {t('attach')}
              <input type="file" multiple hidden accept="image/*,application/pdf,.doc,.docx,.xls,.xlsx,.txt,audio/*,video/*" onChange={(e) => {
                setFiles([...files, ...Array.from(e.target.files ?? []).map((file) => ({ file, caption: '' }))]); e.target.value = ''
              }} />
            </label>
            <button disabled={busy || (!text.trim() && files.length === 0)} onClick={() => void send()}>{t('send')}</button>
          </div>
        </>
      )}
      {err && <p className="error">{err}</p>}
    </div>
  )
}
