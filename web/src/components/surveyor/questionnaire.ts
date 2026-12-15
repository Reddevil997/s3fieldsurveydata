// Interprets a questionnaire definition (docs/api/questionnaire-definition.md) to decide which
// question to show. The server re-validates every submitted survey; checks here are UX only.

export type Text = Record<string, string>
export type ShowIf = { question: string; op: 'equals' | 'not_equals' | 'in' | 'includes' | 'gt' | 'lt'; value: unknown }
export type Question = {
  key: string
  type: 'single_choice' | 'multi_choice' | 'rating' | 'short_text' | 'long_text' | 'number'
  text: Text
  required?: boolean
  options?: { value: string; label: Text }[]
  min?: number
  max?: number
  max_selected?: number
  show_if?: ShowIf
}
export type Section = { key: string; title: Text; questions: Question[] }
export type Definition = { schema: number; languages: string[]; sections: Section[] }
export type QuestionnaireVersion = { id: string; questionnaire_id: string; version: number; definition: Definition; status: string }
export type Answer = string | number | string[]
export type Answers = Record<string, Answer>

export const tr = (t: Text | undefined, lang: string) => (t ? t[lang] || t.en || Object.values(t)[0] || '' : '')

const isAnswered = (v: Answer | undefined) =>
  v !== undefined && v !== '' && !(Array.isArray(v) && v.length === 0) && !(typeof v === 'number' && Number.isNaN(v))

function allQuestions(defn: Definition) {
  const m = new Map<string, Question>()
  for (const s of defn.sections) for (const q of s.questions) m.set(q.key, q)
  return m
}

/** Whether a question is shown, given the answers so far. A question whose condition refers to a hidden question is hidden too. */
export function isVisible(q: Question, answers: Answers, defn: Definition, seen = new Set<string>()): boolean {
  if (!q.show_if) return true
  const c = q.show_if
  if (seen.has(q.key)) return false
  seen.add(q.key)
  const dep = allQuestions(defn).get(c.question)
  if (dep && !isVisible(dep, answers, defn, seen)) return false
  const v = answers[c.question]
  if (!isAnswered(v)) return false
  switch (c.op) {
    case 'equals': return v === c.value
    case 'not_equals': return v !== c.value
    case 'in': return Array.isArray(c.value) && (c.value as unknown[]).includes(v)
    case 'includes': return Array.isArray(v) && v.includes(c.value as string)
    case 'gt': return typeof v === 'number' && typeof c.value === 'number' && v > c.value
    case 'lt': return typeof v === 'number' && typeof c.value === 'number' && v < c.value
    default: return true
  }
}

export const visibleQuestions = (s: Section, answers: Answers, defn: Definition) => s.questions.filter((q) => isVisible(q, answers, defn))

/** Sections with at least one visible question. */
export const visibleSections = (defn: Definition, answers: Answers) => defn.sections.filter((s) => visibleQuestions(s, answers, defn).length > 0)

export type Issue = 'required' | 'too_small' | 'too_large' | 'too_many'

/** UX hints for one question; the server is the authority. */
export function questionIssue(q: Question, v: Answer | undefined): Issue | null {
  if (!isAnswered(v)) return q.required ? 'required' : null
  if ((q.type === 'number' || q.type === 'rating') && typeof v === 'number') {
    const min = q.type === 'rating' ? (q.min ?? 1) : q.min
    const max = q.type === 'rating' ? (q.max ?? 5) : q.max
    if (min !== undefined && v < min) return 'too_small'
    if (max !== undefined && v > max) return 'too_large'
  }
  if (q.type === 'multi_choice' && Array.isArray(v) && q.max_selected && v.length > q.max_selected) return 'too_many'
  return null
}

/** Answers to send: only visible, answered questions (hidden questions must not be answered). */
export function answersToSubmit(defn: Definition, answers: Answers): Answers {
  const out: Answers = {}
  for (const s of defn.sections) for (const q of s.questions) {
    const v = answers[q.key]
    if (isAnswered(v) && isVisible(q, answers, defn)) out[q.key] = typeof v === 'string' ? v.trim() : v
  }
  return out
}
