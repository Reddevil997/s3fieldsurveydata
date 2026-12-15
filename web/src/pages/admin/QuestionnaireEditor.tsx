import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { api } from '../../lib/api'
import { useSession } from '../../lib/session'
import { useAT } from '../../i18n/admin'
import { fmtTime, statusTone, useAction, useGet } from '../../components/admin/hooks'
import { Badge, ErrorBox, Loading } from '../../components/admin/ui'
import QuestionEditor, { TextFields } from '../../components/admin/QuestionEditor'
import { earlierQuestions, move, newQuestion, newSection, renameQuestion } from '../../components/admin/definition'
import type { Definition, Question, Questionnaire, QuestionnaireVersion, VersionSummary } from '../../components/admin/types'

type ValidateResult = { valid: boolean; errors: { path: string; issue: string }[] }

export default function QuestionnaireEditor() {
  const { qid, vid } = useParams<{ qid: string; vid?: string }>()
  const t = useAT()
  const nav = useNavigate()
  const { can } = useSession()
  const q = useGet<Questionnaire & { versions?: VersionSummary[] }>(`/questionnaires/${qid}`)
  const versions = [...(q.data?.versions ?? [])].sort((a, b) => b.version - a.version)
  const versionId = vid ?? q.data?.latest_version?.id ?? versions[0]?.id ?? null
  const v = useGet<QuestionnaireVersion>(versionId ? `/questionnaire-versions/${versionId}` : null)
  const [def, setDef] = useState<Definition | null>(null)
  const [notes, setNotes] = useState('')
  const [mode, setMode] = useState<'visual' | 'json'>('visual')
  const [jsonText, setJsonText] = useState('')
  const [jsonError, setJsonError] = useState('')
  const [result, setResult] = useState<ValidateResult | null>(null)
  const [msg, setMsg] = useState('')
  const act = useAction()

  // Take a fresh copy of the server's definition whenever a different version loads.
  useEffect(() => {
    if (!v.data) return
    const d = v.data
    Promise.resolve().then(() => { setDef(structuredClone(d.definition)); setNotes(d.notes ?? ''); setResult(null); setMsg('') })
  }, [v.data])

  const version = v.data
  const editable = !!version && version.status === 'draft' && can('questionnaires.edit')
  const langs = def?.languages?.length ? def.languages : ['en' as const]

  const current = (): Definition | null => {
    if (mode === 'visual') return def
    try { const d = JSON.parse(jsonText) as Definition; setJsonError(''); return d } catch (e) { setJsonError((e as Error).message); return null }
  }
  const switchMode = (m: 'visual' | 'json') => {
    if (m === mode) return
    if (m === 'json') { setJsonText(JSON.stringify(def, null, 2)); setMode('json'); return }
    const d = current(); if (d) { setDef(d); setMode('visual') }
  }
  const validate = async (d: Definition) => {
    const r = await act.run(() => api<ValidateResult>('/questionnaires/validate', { method: 'POST', json: { definition: d } }))
    if (r) setResult(r.value)
    return r?.value.valid ?? false
  }
  const save = async () => {
    const d = current(); if (!d || !version) return false
    const r = await act.run(() => api(`/questionnaire-versions/${version.id}`, { method: 'PUT', json: { definition: d, notes: notes || null } }))
    if (r) { setMsg(t('saved')); setDef(d) }
    return !!r
  }
  const transition = async (path: string, json?: unknown) => {
    if (!version) return
    if (await act.run(() => api(`/questionnaire-versions/${version.id}/${path}`, { method: 'POST', json }))) { q.reload(); v.reload() }
  }

  const update = (fn: (d: Definition) => Definition) => setDef((d) => (d ? fn(d) : d))
  const setSection = (si: number, patch: Partial<Definition['sections'][number]>) =>
    update((d) => ({ ...d, sections: d.sections.map((s, i) => (i === si ? { ...s, ...patch } : s)) }))
  const setQuestions = (si: number, fn: (qs: Question[]) => Question[]) =>
    update((d) => ({ ...d, sections: d.sections.map((s, i) => (i === si ? { ...s, questions: fn(s.questions) } : s)) }))

  return (
    <>
      <p><Link to={q.data ? `/admin/projects/${q.data.project_id}` : '/admin/projects'}>← {t('back')}</Link></p>
      <ErrorBox error={q.error || v.error} />
      <Loading on={q.loading && !q.data} />
      {q.data && (
        <div className="card">
          <div className="row">
            <h2 style={{ margin: 0 }}>{q.data.title}</h2>
            {versions.length > 0 && (
              <label>{t('version')}
                <select value={versionId ?? ''} onChange={(e) => nav(`/admin/questionnaires/${qid}/versions/${e.target.value}`)}>
                  {versions.map((x) => <option key={x.id} value={x.id}>v{x.version} · {x.status}</option>)}
                </select>
              </label>
            )}
            {version && <Badge tone={statusTone(version.status)}>{version.status}</Badge>}
            {version?.frozen && <Badge>{t('frozen')}</Badge>}
            {version?.source && <Badge>{t('source')}: {version.source}</Badge>}
          </div>
          {version?.approved_at && <p className="muted">{t('approved')}: {fmtTime(version.approved_at)}</p>}
          {version?.rejection_reason && <p className="error">{t('reason')}: {version.rejection_reason}</p>}
          {version && !editable && <p className="muted">{t('read_only')}</p>}
          <div className="row">
            <button className={mode === 'visual' ? '' : 'secondary'} onClick={() => switchMode('visual')}>{t('visual')}</button>
            <button className={mode === 'json' ? '' : 'secondary'} onClick={() => switchMode('json')}>{t('json')}</button>
            <span style={{ marginLeft: 'auto' }} />
            {def && <button className="secondary" disabled={act.busy} onClick={() => { const d = current(); if (d) validate(d) }}>{t('validate')}</button>}
            {editable && <button disabled={act.busy} onClick={save}>{t('save_draft')}</button>}
            {editable && <button disabled={act.busy} onClick={async () => { if (await save()) transition('submit') }}>{t('submit_approval')}</button>}
            {version && version.status !== 'draft' && can('questionnaires.edit') && (
              <button className="secondary" disabled={act.busy} onClick={async () => {
                const d = current(); if (!d) return
                const r = await act.run(() => api<QuestionnaireVersion>(`/questionnaires/${qid}/versions`, { method: 'POST', json: { definition: d, notes: notes || null, source: 'manual' } }))
                if (r) { q.reload(); nav(`/admin/questionnaires/${qid}/versions/${r.value.id}`) }
              }}>{t('new_version')}</button>
            )}
            {version?.status === 'pending_approval' && can('questionnaires.approve') && (
              <>
                <button disabled={act.busy} onClick={() => transition('approve')}>{t('approve')}</button>
                <button className="danger" disabled={act.busy} onClick={() => { const reason = prompt(t('reason')); if (reason) transition('reject', { reason }) }}>{t('reject')}</button>
              </>
            )}
          </div>
          <label>{t('notes')}<textarea rows={2} value={notes} disabled={!editable} onChange={(e) => setNotes(e.target.value)} /></label>
          {msg && <p className="muted">{msg}</p>}
          <ErrorBox error={act.error} />
          {jsonError && <p className="error">{jsonError}</p>}
          {result && (result.valid
            ? <p><Badge tone="ok">{t('valid')}</Badge></p>
            : <ul className="error">{result.errors.map((e, i) => <li key={i}><code>{e.path}</code>: {e.issue}</li>)}</ul>)}
        </div>
      )}

      {def && mode === 'json' && (
        <div className="card"><textarea className="code" value={jsonText} readOnly={!editable} onChange={(e) => setJsonText(e.target.value)} /></div>
      )}

      {def && mode === 'visual' && (
        <div className="card">
          <h3>{t('builder')}</h3>
          {def.sections.map((s, si) => (
            <div key={si} className="section">
              <fieldset disabled={!editable} style={{ border: 0, padding: 0 }}>
                <div className="row">
                  <b>{t('section')} {si + 1}</b>
                  <label>{t('key')}<input value={s.key} onChange={(e) => setSection(si, { key: e.target.value })} /></label>
                  <span style={{ marginLeft: 'auto' }}>
                    <button className="small secondary" onClick={() => update((d) => ({ ...d, sections: move(d.sections, si, -1) }))}>{t('move_up')}</button>
                    <button className="small secondary" onClick={() => update((d) => ({ ...d, sections: move(d.sections, si, 1) }))}>{t('move_down')}</button>
                    <button className="small danger" onClick={() => { if (confirm(t('confirm_delete'))) update((d) => ({ ...d, sections: d.sections.filter((_, i) => i !== si) })) }}>{t('remove')}</button>
                  </span>
                </div>
                <TextFields value={s.title} langs={langs} onChange={(title) => setSection(si, { title })} />
              </fieldset>
              {s.questions.map((qq, qi) => (
                <QuestionEditor key={qi} q={qq} langs={langs} readOnly={!editable} earlier={earlierQuestions(def, si, qi)}
                  onChange={(nq) => setQuestions(si, (qs) => qs.map((x, j) => (j === qi ? nq : x)))}
                  onRename={(key) => update((d) => renameQuestion(d, qq.key, key))}
                  onRemove={() => setQuestions(si, (qs) => qs.filter((_, j) => j !== qi))}
                  onMove={(delta) => setQuestions(si, (qs) => move(qs, qi, delta))} />
              ))}
              {editable && <button className="small secondary" onClick={() => setQuestions(si, (qs) => [...qs, newQuestion(def)])}>{t('add_question')}</button>}
            </div>
          ))}
          {editable && <button className="secondary" onClick={() => update((d) => ({ ...d, sections: [...d.sections, newSection(d)] }))}>{t('add_section')}</button>}
        </div>
      )}
    </>
  )
}
