import { tr, type Answer, type Question } from './questionnaire'

/** One input for one question type; large touch targets for phones. */
export default function QuestionInput({ q, lang, value, onChange }: { q: Question; lang: string; value: Answer | undefined; onChange: (v: Answer | undefined) => void }) {
  switch (q.type) {
    case 'single_choice':
      return (
        <div className="choices">
          {q.options?.map((o) => (
            <label key={o.value} className={`choice ${value === o.value ? 'on' : ''}`}>
              <input type="radio" name={q.key} checked={value === o.value} onChange={() => onChange(o.value)} />
              {tr(o.label, lang)}
            </label>
          ))}
        </div>
      )
    case 'multi_choice': {
      const sel = Array.isArray(value) ? value : []
      return (
        <div className="choices">
          {q.options?.map((o) => (
            <label key={o.value} className={`choice ${sel.includes(o.value) ? 'on' : ''}`}>
              <input type="checkbox" checked={sel.includes(o.value)} onChange={(e) => {
                const next = e.target.checked ? [...sel, o.value] : sel.filter((x) => x !== o.value)
                onChange(next.length ? next : undefined)
              }} />
              {tr(o.label, lang)}
            </label>
          ))}
        </div>
      )
    }
    case 'rating': {
      const min = q.min ?? 1, max = q.max ?? 5
      return (
        <div className="rating">
          {Array.from({ length: max - min + 1 }, (_, i) => min + i).map((n) => (
            <button key={n} type="button" className={value === n ? '' : 'secondary'} onClick={() => onChange(value === n ? undefined : n)}>{n}</button>
          ))}
        </div>
      )
    }
    case 'number':
      return <input type="number" inputMode="decimal" min={q.min} max={q.max} value={typeof value === 'number' ? value : ''}
        onChange={(e) => onChange(e.target.value === '' ? undefined : Number(e.target.value))} />
    case 'long_text':
      return <textarea rows={4} value={typeof value === 'string' ? value : ''} onChange={(e) => onChange(e.target.value || undefined)} />
    default:
      return <input value={typeof value === 'string' ? value : ''} onChange={(e) => onChange(e.target.value || undefined)} />
  }
}
