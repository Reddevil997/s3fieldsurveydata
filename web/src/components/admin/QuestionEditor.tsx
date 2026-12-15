import { useAT } from '../../i18n/admin'
import { isChoice, OPS, QTYPES, retype, setText } from './definition'
import type { I18nText, Lang, Question, ShowIf } from './types'

export function TextFields({ value, langs, onChange, multiline }: { value: I18nText; langs: Lang[]; onChange: (v: I18nText) => void; multiline?: boolean }) {
  return (
    <div className="row">
      {langs.map((l) => (
        <label key={l} style={{ flex: 1 }}>{l}{l === 'en' ? ' *' : ''}
          {multiline
            ? <textarea rows={2} value={value[l] ?? ''} onChange={(e) => onChange(setText(value, l, e.target.value))} />
            : <input value={value[l] ?? ''} onChange={(e) => onChange(setText(value, l, e.target.value))} />}
        </label>
      ))}
    </div>
  )
}

const num = (s: string) => (s === '' ? undefined : Number(s))

export default function QuestionEditor({ q, langs, earlier, readOnly, onChange, onRename, onRemove, onMove }: {
  q: Question; langs: Lang[]; earlier: Question[]; readOnly: boolean
  onChange: (q: Question) => void; onRename: (key: string) => void; onRemove: () => void; onMove: (delta: number) => void
}) {
  const t = useAT()
  const set = (patch: Partial<Question>) => onChange({ ...q, ...patch })
  const target = earlier.find((x) => x.key === q.show_if?.question)
  return (
    <fieldset className="q" disabled={readOnly}>
      <div className="row">
        <label>{t('key')}<input value={q.key} pattern="^[a-z][a-z0-9_]{0,63}$" onChange={(e) => onRename(e.target.value)} /></label>
        <label>{t('type')}<select value={q.type} onChange={(e) => onChange(retype(q, e.target.value as Question['type']))}>{QTYPES.map((x) => <option key={x}>{x}</option>)}</select></label>
        <label style={{ flexDirection: 'row', alignItems: 'center', minWidth: 0 }}><input type="checkbox" checked={!!q.required} onChange={(e) => set({ required: e.target.checked })} /> {t('required')}</label>
        <span style={{ marginLeft: 'auto' }}>
          <button type="button" className="small secondary" onClick={() => onMove(-1)}>{t('move_up')}</button>
          <button type="button" className="small secondary" onClick={() => onMove(1)}>{t('move_down')}</button>
          <button type="button" className="small danger" onClick={onRemove}>{t('remove')}</button>
        </span>
      </div>
      <b className="muted">{t('text')}</b>
      <TextFields value={q.text} langs={langs} multiline onChange={(text) => set({ text })} />

      {isChoice(q.type) && (
        <>
          <b className="muted">{t('options')}</b>
          {(q.options ?? []).map((o, i) => (
            <div key={i} className="row">
              <label>{t('value')}<input value={o.value} onChange={(e) => set({ options: q.options!.map((x, j) => (j === i ? { ...x, value: e.target.value } : x)) })} /></label>
              {langs.map((l) => (
                <label key={l} style={{ flex: 1 }}>{t('label')} {l}
                  <input value={o.label[l] ?? ''} onChange={(e) => set({ options: q.options!.map((x, j) => (j === i ? { ...x, label: setText(x.label, l, e.target.value) } : x)) })} />
                </label>
              ))}
              <button type="button" className="small secondary" onClick={() => set({ options: q.options!.filter((_, j) => j !== i) })}>{t('remove')}</button>
            </div>
          ))}
          <button type="button" className="small secondary" onClick={() => set({ options: [...(q.options ?? []), { value: `option_${(q.options?.length ?? 0) + 1}`, label: { en: '' } }] })}>{t('add_option')}</button>
          {q.type === 'multi_choice' && (
            <label style={{ maxWidth: '10rem', marginTop: '.5rem' }}>{t('max_selected')}<input type="number" min={1} value={q.max_selected ?? ''} onChange={(e) => set({ max_selected: num(e.target.value) })} /></label>
          )}
        </>
      )}
      {(q.type === 'rating' || q.type === 'number') && (
        <div className="row">
          <label>{t('min')}<input type="number" value={q.min ?? ''} onChange={(e) => set({ min: num(e.target.value) })} /></label>
          <label>{t('max')}<input type="number" value={q.max ?? ''} onChange={(e) => set({ max: num(e.target.value) })} /></label>
        </div>
      )}

      <b className="muted">{t('show_if')}</b>
      <div className="row">
        <label>{t('question')}
          <select value={q.show_if?.question ?? ''} onChange={(e) => {
            if (!e.target.value) { const next = { ...q }; delete next.show_if; onChange(next); return }
            set({ show_if: { question: e.target.value, op: 'equals', value: '' } })
          }}>
            <option value="">{t('always')}</option>
            {earlier.map((x) => <option key={x.key} value={x.key}>{x.key} — {x.text.en}</option>)}
          </select>
        </label>
        {q.show_if && (
          <>
            <label>{t('op')}<select value={q.show_if.op} onChange={(e) => {
              const op = e.target.value as ShowIf['op']
              set({ show_if: { ...q.show_if!, op, value: op === 'in' ? [] : '' } })
            }}>{OPS.map((o) => <option key={o}>{o}</option>)}</select></label>
            <ShowIfValue showIf={q.show_if} target={target} onChange={(value) => set({ show_if: { ...q.show_if!, value } })} />
          </>
        )}
      </div>
    </fieldset>
  )
}

function ShowIfValue({ showIf, target, onChange }: { showIf: ShowIf; target?: Question; onChange: (v: unknown) => void }) {
  const t = useAT()
  const options = target?.options ?? []
  if (showIf.op === 'gt' || showIf.op === 'lt') {
    return <label>{t('value')}<input type="number" value={String(showIf.value ?? '')} onChange={(e) => onChange(e.target.value === '' ? '' : Number(e.target.value))} /></label>
  }
  if (showIf.op === 'in') {
    const vals = Array.isArray(showIf.value) ? (showIf.value as string[]) : []
    if (!options.length) {
      return <label>{t('value')}<input value={vals.join(', ')} onChange={(e) => onChange(e.target.value.split(',').map((x) => x.trim()).filter(Boolean))} /></label>
    }
    return (
      <div className="row">{options.map((o) => (
        <label key={o.value} style={{ flexDirection: 'row', alignItems: 'center', minWidth: 0 }}>
          <input type="checkbox" checked={vals.includes(o.value)} onChange={(e) => onChange(e.target.checked ? [...vals, o.value] : vals.filter((v) => v !== o.value))} /> {o.label.en || o.value}
        </label>
      ))}</div>
    )
  }
  if (options.length) {
    return <label>{t('value')}<select value={String(showIf.value ?? '')} onChange={(e) => onChange(e.target.value)}>
      <option value="">{t('choose')}</option>{options.map((o) => <option key={o.value} value={o.value}>{o.label.en || o.value}</option>)}
    </select></label>
  }
  const numeric = target?.type === 'rating' || target?.type === 'number'
  return <label>{t('value')}<input type={numeric ? 'number' : 'text'} value={String(showIf.value ?? '')} onChange={(e) => onChange(numeric && e.target.value !== '' ? Number(e.target.value) : e.target.value)} /></label>
}
