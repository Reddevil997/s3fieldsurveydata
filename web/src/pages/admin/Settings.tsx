// Superroot settings screen. Every field, label, bound and choice comes from GET /v1/settings;
// the server validates and applies changes. Secrets are write-only.
import { useMemo, useState } from 'react'
import { api, HttpError } from '../../lib/api'
import { useAT } from '../../i18n/admin'
import { useAction, useGet } from '../../components/admin/hooks'
import { Badge, ErrorBox, Loading } from '../../components/admin/ui'

type Item = {
  key: string; group: string; label: string; help: string
  kind: 'int' | 'str' | 'choice' | 'languages' | 'timezone' | 'url'
  min: number | null; max: number | null; unit: string; choices: string[]; secret: boolean
  value: unknown; default: unknown; has_value: boolean; overridden: boolean
}
type SettingsView = { groups: { key: string; label: string }[]; items: Item[] }

const MB = 1024 * 1024
const LANG_NAMES: Record<string, string> = { te: 'Telugu', hi: 'Hindi', en: 'English' }
// Byte sizes are edited in MB for readability; the server stores bytes.
const toInput = (it: Item, v: unknown) => (it.unit === 'bytes' && typeof v === 'number' ? +(v / MB).toFixed(2) : v)
const fromInput = (it: Item, v: number) => (it.unit === 'bytes' ? Math.round(v * MB) : v)
const unitLabel = (it: Item) => (it.unit === 'bytes' ? 'MB' : it.unit)
const show = (it: Item, v: unknown) => (Array.isArray(v) ? v.map((x) => LANG_NAMES[x] ?? x).join(', ') : `${toInput(it, v)}${unitLabel(it) ? ` ${unitLabel(it)}` : ''}`)

export default function Settings() {
  const t = useAT()
  const view = useGet<SettingsView>('/settings')
  const [savedView, setData] = useState<SettingsView | null>(null)
  const data = savedView ?? view.data
  const [draft, setDraft] = useState<Record<string, unknown>>({})
  const [saved, setSaved] = useState(false)
  const act = useAction()

  const set = (key: string, value: unknown) => { setSaved(false); setDraft((d) => ({ ...d, [key]: value })) }
  const changes = useMemo(() => {
    const out: Record<string, unknown> = {}
    for (const [k, v] of Object.entries(draft)) {
      const it = data?.items.find((x) => x.key === k)
      if (!it) continue
      if (it.secret ? v !== '' : JSON.stringify(v) !== JSON.stringify(it.value)) out[k] = v
    }
    return out
  }, [draft, data])

  const save = async (payload: Record<string, unknown>) => {
    const r = await act.run(() => api<SettingsView>('/settings', { method: 'PATCH', json: { changes: payload } }))
    if (r) { setData(r.value); setDraft({}); setSaved(true) }
  }

  const fieldErrors: Record<string, string> = {}
  if (act.error instanceof HttpError) for (const d of act.error.error.details ?? []) if (d.field) fieldErrors[d.field] = d.issue

  if (!data) return <><Loading on={view.loading} /><ErrorBox error={view.error} /></>
  return (
    <>
      <div className="row"><h2 style={{ margin: 0 }}>{t('settings')}</h2></div>
      <p className="muted">Changes take effect immediately, without restarting the server. Phones pick them up the next time the app opens. The server address, database and storage stay in the server's <code>.env</code> file.</p>
      {data.groups.map((g) => (
        <section className="card" key={g.key}>
          <h3>{g.label}</h3>
          <div className="settings-grid">
            {data.items.filter((it) => it.group === g.key).map((it) => (
              <Field key={it.key} it={it} value={it.key in draft ? draft[it.key] : it.value} onChange={(v) => set(it.key, v)}
                onReset={() => save({ [it.key]: null })} busy={act.busy} problem={fieldErrors[it.key]} />
            ))}
          </div>
        </section>
      ))}
      <ErrorBox error={act.error} />
      {saved && <p className="ok-text">{t('saved')}</p>}
      <div className="row sticky-actions">
        <button disabled={act.busy || Object.keys(changes).length === 0} onClick={() => save(changes)}>
          {t('save_changes')}{Object.keys(changes).length ? ` (${Object.keys(changes).length})` : ''}
        </button>
        {Object.keys(draft).length > 0 && <button className="secondary" onClick={() => setDraft({})}>{t('cancel')}</button>}
      </div>
    </>
  )
}

function Field({ it, value, onChange, onReset, busy, problem }: { it: Item; value: unknown; onChange: (v: unknown) => void; onReset: () => void; busy: boolean; problem?: string }) {
  const t = useAT()
  let input
  if (it.kind === 'int') {
    input = (
      <input type="number" step={it.unit === 'bytes' ? 0.25 : 1}
        min={it.min != null ? toInput(it, it.min) as number : undefined} max={it.max != null ? toInput(it, it.max) as number : undefined}
        value={String(toInput(it, value) ?? '')} onChange={(e) => onChange(e.target.value === '' ? '' : fromInput(it, Number(e.target.value)))} />
    )
  } else if (it.kind === 'choice') {
    input = <select value={String(value ?? '')} onChange={(e) => onChange(e.target.value)}>{it.choices.map((c) => <option key={c}>{c}</option>)}</select>
  } else if (it.kind === 'languages') {
    const cur = (value as string[]) ?? []
    input = (
      <div className="checks">{it.choices.map((c) => (
        <label key={c} className="check"><input type="checkbox" checked={cur.includes(c)}
          onChange={(e) => onChange(e.target.checked ? [...cur, c] : cur.filter((x) => x !== c))} />{LANG_NAMES[c] ?? c}</label>
      ))}</div>
    )
  } else if (it.secret) {
    input = <input type="password" autoComplete="off" placeholder={it.has_value ? '••••••••' : ''} value={String(value ?? '')} onChange={(e) => onChange(e.target.value)} />
  } else {
    input = <input type="text" value={String(value ?? '')} onChange={(e) => onChange(e.target.value)} />
  }
  return (
    <div className="setting">
      <label>
        <span>{it.label}{it.unit && it.kind === 'int' ? ` (${unitLabel(it)})` : ''} {it.overridden && <Badge tone="warn">{t('changed_from_default')}</Badge>}</span>
        {input}
      </label>
      {problem && <div className="error" role="alert">{problem}</div>}
      {it.help && <div className="muted">{it.help}</div>}
      {it.secret
        ? <div className="muted">{it.has_value ? t('secret_set') : t('secret_unset')}</div>
        : it.overridden && <div className="muted">{t('default_value')}: {show(it, it.default)}</div>}
      {it.overridden && <button type="button" className="small secondary" disabled={busy} onClick={onReset}>{t('reset_default')}</button>}
    </div>
  )
}
