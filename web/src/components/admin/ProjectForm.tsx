import { useState } from 'react'
import { useAT } from '../../i18n/admin'
import { splitList } from './hooks'
import type { Project } from './types'

export type ProjectInput = Pick<Project, 'name' | 'brief' | 'target_audience' | 'goals' | 'target_count' | 'respondent_fields'> & { status?: Project['status'] }

export default function ProjectForm({ initial, withStatus, busy, onSubmit, onCancel }: {
  initial?: Project; withStatus?: boolean; busy?: boolean; onSubmit: (p: ProjectInput) => void; onCancel?: () => void
}) {
  const t = useAT()
  const [f, setF] = useState({
    name: initial?.name ?? '', brief: initial?.brief ?? '', target_audience: initial?.target_audience ?? '', goals: initial?.goals ?? '',
    target_count: String(initial?.target_count ?? ''), respondent_fields: (initial?.respondent_fields ?? []).join(', '), status: initial?.status ?? 'draft',
  })
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  return (
    <form onSubmit={(e) => {
      e.preventDefault()
      const body: ProjectInput = { name: f.name, brief: f.brief, target_audience: f.target_audience, goals: f.goals,
        target_count: Number(f.target_count || 0), respondent_fields: splitList(f.respondent_fields) }
      if (withStatus) body.status = f.status as Project['status']
      onSubmit(body)
    }}>
      <div className="row">
        <label style={{ flex: 2 }}>{t('name')}<input required value={f.name} onChange={set('name')} /></label>
        <label>{t('target_count')}<input type="number" min={0} value={f.target_count} onChange={set('target_count')} /></label>
        {withStatus && <label>{t('status')}<select value={f.status} onChange={set('status')}><option>draft</option><option>active</option><option>closed</option></select></label>}
      </div>
      <label>{t('brief')}<textarea rows={3} value={f.brief} onChange={set('brief')} /></label>
      <label>{t('target_audience')}<textarea rows={2} value={f.target_audience} onChange={set('target_audience')} /></label>
      <label>{t('goals')}<textarea rows={2} value={f.goals} onChange={set('goals')} /></label>
      <label>{t('respondent_fields')}<input value={f.respondent_fields} onChange={set('respondent_fields')} placeholder="name, age, gender, area" /></label>
      <div className="row" style={{ marginTop: '.75rem' }}>
        <button type="submit" disabled={busy}>{t('save')}</button>
        {onCancel && <button type="button" className="secondary" onClick={onCancel}>{t('cancel')}</button>}
      </div>
    </form>
  )
}
