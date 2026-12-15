import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { Page } from '../../lib/api'
import { enqueue, newId, ref } from '../../lib/outbox'
import { currentFix, latestFix, recordPoint, type Fix } from '../../lib/location'
import { Recorder, discardRecording, extensionFor, orphanRecordings, recordingSupported, type Recording } from '../../lib/recorder'
import { FileTooLarge, queueFile } from '../../lib/uploader'
import { readCache, useCached, type ClientConfig, type Project } from '../../components/surveyor/cache'
import { addMySurvey } from '../../components/surveyor/mine'
import { fmtTime, useST, useUiLang } from '../../components/surveyor/strings'
import QuestionInput from '../../components/surveyor/QuestionInput'
import {
  answersToSubmit, questionIssue, tr, visibleQuestions, visibleSections,
  type Answer, type Answers, type QuestionnaireVersion,
} from '../../components/surveyor/questionnaire'

type Draft = { client_id: string; qv_id: string; started_at: string; answers: Answers; profile: Record<string, string>; lang: string; step: number; rec_id?: string }
const draftKey = (projectId: string) => `fs.draft.${projectId}`
const loadDraft = (projectId: string): Draft | null => { try { return JSON.parse(localStorage.getItem(draftKey(projectId)) || 'null') } catch { return null } }

export default function SurveyRunner({ config }: { config?: ClientConfig }) {
  const { projectId = '' } = useParams()
  const t = useST()
  const uiLang = useUiLang()
  const qv = useCached<QuestionnaireVersion>(`/projects/${projectId}/active-questionnaire`)
  const projectFetched = useCached<Project>(`/projects/${projectId}`)
  const project = projectFetched.data ?? readCache<Page<Project>>('/projects')?.items.find((p) => p.id === projectId)

  const [draft, setDraft] = useState<Draft | null>(() => loadDraft(projectId))
  const [restored] = useState(() => !!loadDraft(projectId))
  const [showIssues, setShowIssues] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [err, setErr] = useState('')
  const [done, setDone] = useState<string | null>(null)
  const recorder = useRef<Recorder | null>(null)
  const [recState, setRecState] = useState<'idle' | 'recording' | 'stopped'>(() => (loadDraft(projectId)?.rec_id ? 'stopped' : 'idle'))
  const [recSeconds, setRecSeconds] = useState(0)
  const stoppedRec = useRef<Recording | null>(null)

  const defn = qv.data?.definition

  // Start a fresh draft when the questionnaire is known and none exists (or it was for an older version).
  useEffect(() => {
    if (!qv.data || done) return
    if (draft && draft.qv_id === qv.data.id) return
    const langs = qv.data.definition.languages
    const d: Draft = { client_id: newId(), qv_id: qv.data.id, started_at: new Date().toISOString(), answers: {}, profile: {}, lang: langs.includes(uiLang) ? uiLang : langs[0] ?? 'en', step: 0 }
    setDraft(d)
  }, [qv.data, draft, uiLang, done])

  useEffect(() => { if (draft && !done) localStorage.setItem(draftKey(projectId), JSON.stringify(draft)) }, [draft, projectId, done])

  useEffect(() => {
    if (recState !== 'recording') return
    const timer = window.setInterval(() => setRecSeconds(Math.round((Date.now() - (recorder.current?.started_at ?? Date.now())) / 1000)), 1000)
    return () => window.clearInterval(timer)
  }, [recState])

  // Stop the microphone if the surveyor leaves the screen; the audio stays saved on the device.
  useEffect(() => () => { if (recorder.current?.recording) void recorder.current.stop() }, [])

  if (done) {
    return (
      <section className="card">
        <p className="ok">{t('submitted')}</p>
        <div className="row">
          <Link className="button" to={`/field/surveys/${done}/insights`}>{t('add_insights')}</Link>
          <button className="secondary" onClick={() => { setDone(null); setDraft(null); setRecState('idle'); stoppedRec.current = null }}>{t('new_survey')}</button>
        </div>
      </section>
    )
  }
  if (qv.loading && !qv.data) return <section className="card"><p>…</p></section>
  if (!qv.data || !defn || !draft) {
    return <section className="card"><p>{qv.error?.status === 404 ? t('no_questionnaire') : t('questionnaire_offline')}</p><Link to="/field">{t('back')}</Link></section>
  }

  const sections = visibleSections(defn, draft.answers)
  const lastStep = sections.length + 1 // 0 = respondent, 1..n = sections, n+1 = review
  const step = Math.min(draft.step, lastStep)
  const update = (patch: Partial<Draft>) => setDraft({ ...draft, ...patch })
  const setAnswer = (key: string, v: Answer | undefined) => {
    const answers = { ...draft.answers }
    if (v === undefined) delete answers[key]; else answers[key] = v
    update({ answers })
  }

  const sectionIssues = (i: number) => {
    const s = sections[i - 1]
    return s ? visibleQuestions(s, draft.answers, defn).filter((q) => questionIssue(q, draft.answers[q.key])) : []
  }
  const goNext = () => {
    if (step >= 1 && step <= sections.length && sectionIssues(step).length) { setShowIssues(true); return }
    setShowIssues(false); update({ step: step + 1 }); window.scrollTo(0, 0)
  }

  const startRec = async () => {
    setErr('')
    try {
      const r = new Recorder(); await r.start()
      recorder.current = r; setRecSeconds(0); setRecState('recording'); update({ rec_id: r.rec_id })
    } catch { setErr(t('mic_denied')) }
  }
  const stopRec = async () => {
    if (!recorder.current) return
    stoppedRec.current = await recorder.current.stop()
    setRecState('stopped')
  }
  const discardRec = async () => {
    if (recorder.current?.recording) await recorder.current.cancel()
    else if (draft.rec_id) await discardRecording(draft.rec_id)
    recorder.current = null; stoppedRec.current = null; setRecState('idle'); update({ rec_id: undefined })
  }

  const startOver = async () => {
    await discardRec()
    localStorage.removeItem(draftKey(projectId)); setDraft(null)
  }

  const submit = async () => {
    setErr(''); setSubmitting(true)
    try {
      // Audio: finish the recording (or recover one saved before a reload).
      let rec: Recording | null = stoppedRec.current
      if (recorder.current?.recording) rec = await recorder.current.stop()
      if (!rec && draft.rec_id) rec = (await orphanRecordings()).find((r) => r.rec_id === draft.rec_id) ?? null

      let fix: Fix | null = latestFix()
      if (!fix || Date.now() - fix.at > 120000) { try { fix = await currentFix(8000) } catch { /* submit without location; the server flags it */ } }

      const client_id = draft.client_id
      const submitted_at = new Date().toISOString()
      const respondentLabel = Object.values(draft.profile).find((v) => v.trim()) ?? ''
      await enqueue('survey', '/surveys', {
        client_id, project_id: projectId, questionnaire_version_id: draft.qv_id,
        respondent: { profile: Object.fromEntries(Object.entries(draft.profile).filter(([, v]) => v.trim())) },
        answers: answersToSubmit(defn, draft.answers), started_at: draft.started_at, submitted_at, language: draft.lang,
        ...(fix ? { location: { lat: fix.lat, lng: fix.lng, accuracy_m: fix.accuracy_m } } : {}),
      }, { client_id, meta: { project_name: project?.name ?? '', respondent: respondentLabel } })
      if (fix) await recordPoint('survey', fix)

      let recording_upload_id: string | undefined
      if (rec && rec.blob.size > 0) {
        try {
          const f = await queueFile(rec.blob, `interview-${submitted_at.slice(0, 19).replace(/[:T]/g, '-')}.${extensionFor(rec.mime)}`, 'recording', config?.recording_max_upload_bytes, { survey_client_id: client_id })
          recording_upload_id = f.upload_client_id
          await enqueue('recording', `/surveys/${ref(client_id)}/recordings`, {
            client_id: newId(), file_id: f.file_ref, duration_seconds: rec.duration_seconds, started_at: new Date(rec.started_at).toISOString(),
          }, { meta: { survey_client_id: client_id } })
          await discardRecording(rec.rec_id)
        } catch (e) {
          if (!(e instanceof FileTooLarge)) throw e
          setErr(`${t('file_too_large')}: ${e.filename}`)
        }
      }
      addMySurvey({ client_id, project_id: projectId, project_name: project?.name ?? '', submitted_at, respondent_label: respondentLabel, recording_upload_id })
      localStorage.removeItem(draftKey(projectId))
      recorder.current = null; stoppedRec.current = null
      setDone(client_id)
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally { setSubmitting(false) }
  }

  const lang = draft.lang
  return (
    <section className="card runner">
      <header className="runner-head">
        <h2>{project?.name ?? ''}</h2>
        <span className="muted">{step}/{lastStep}</span>
      </header>
      {restored && step > 0 && <p className="muted">{t('resume_draft')} <button className="link" onClick={startOver}>{t('start_over')}</button></p>}

      <div className="recbar">
        {recState === 'idle' && recordingSupported() && <button className="secondary" onClick={startRec}>● {t('record_interview')}</button>}
        {recState === 'recording' && <><span className="rec">● {t('recording')} {Math.floor(recSeconds / 60)}:{String(recSeconds % 60).padStart(2, '0')}</span><button className="secondary" onClick={stopRec}>{t('stop_recording')}</button></>}
        {recState === 'stopped' && <><span className="ok">{t('recorded')}</span><button className="link" onClick={discardRec}>{t('discard')}</button></>}
      </div>

      {step === 0 && (
        <div className="stack">
          <label>{t('language')}
            <select value={lang} onChange={(e) => update({ lang: e.target.value })}>
              {defn.languages.map((l) => <option key={l} value={l}>{{ en: 'English', te: 'తెలుగు', hi: 'हिन्दी' }[l] ?? l}</option>)}
            </select>
          </label>
          {(project?.respondent_fields ?? []).length > 0 && <h3>{t('respondent')}</h3>}
          {(project?.respondent_fields ?? []).map((f) => (
            <label key={f}>{f}<input value={draft.profile[f] ?? ''} onChange={(e) => update({ profile: { ...draft.profile, [f]: e.target.value } })} /></label>
          ))}
        </div>
      )}

      {step >= 1 && step <= sections.length && (() => {
        const s = sections[step - 1]
        return (
          <div className="stack">
            <h3>{tr(s.title, lang)}</h3>
            {visibleQuestions(s, draft.answers, defn).map((q) => {
              const issue = showIssues ? questionIssue(q, draft.answers[q.key]) : null
              return (
                <div key={q.key} className={`question ${issue ? 'has-issue' : ''}`}>
                  <p className="qtext">{tr(q.text, lang)}{q.required && <span className="req"> *</span>}</p>
                  <QuestionInput q={q} lang={lang} value={draft.answers[q.key]} onChange={(v) => setAnswer(q.key, v)} />
                  {issue && <p className="error">{t(issue)}</p>}
                </div>
              )
            })}
          </div>
        )
      })()}

      {step === lastStep && (
        <div className="stack">
          <h3>{t('review')}</h3>
          <dl className="review">
            {sections.flatMap((s) => visibleQuestions(s, draft.answers, defn)).map((q) => {
              const v = draft.answers[q.key]
              const show = (x: string) => tr(q.options?.find((o) => o.value === x)?.label, lang) || x
              return <div key={q.key}><dt>{tr(q.text, lang)}</dt><dd>{v === undefined ? '—' : Array.isArray(v) ? v.map(show).join(', ') : typeof v === 'string' ? show(v) : String(v)}</dd></div>
            })}
          </dl>
          <p className="muted">{fmtTime(draft.started_at)}</p>
        </div>
      )}

      {err && <p className="error">{err}</p>}
      <div className="row nav">
        {step > 0 && <button className="secondary" onClick={() => update({ step: step - 1 })}>{t('back')}</button>}
        {step < lastStep && <button onClick={goNext}>{t('next')}</button>}
        {step === lastStep && <button disabled={submitting} onClick={submit}>{t('submit')}</button>}
      </div>
    </section>
  )
}
