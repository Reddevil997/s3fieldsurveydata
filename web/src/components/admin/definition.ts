// Pure helpers for editing a questionnaire definition in the builder. They only shape the
// JSON; the server's /questionnaires/validate is the authority on whether it is valid.
import type { Definition, I18nText, Lang, QType, Question, Section, ShowIf } from './types'

export const QTYPES: QType[] = ['single_choice', 'multi_choice', 'rating', 'short_text', 'long_text', 'number']
export const OPS: ShowIf['op'][] = ['equals', 'not_equals', 'in', 'includes', 'gt', 'lt']
export const isChoice = (t: QType) => t === 'single_choice' || t === 'multi_choice'

export function starterDefinition(languages?: string[]): Definition {
  const langs = (languages?.length ? languages : ['en']) as Lang[]
  return {
    schema: 1,
    languages: langs.includes('en') ? langs : ['en', ...langs],
    sections: [{ key: 'section_1', title: { en: 'Section 1' }, questions: [{ key: 'q1', type: 'short_text', text: { en: 'Question 1' }, required: false }] }],
  }
}

export function allKeys(d: Definition): string[] {
  return d.sections.flatMap((s) => [s.key, ...s.questions.map((q) => q.key)])
}

export function uniqueKey(d: Definition, prefix: string): string {
  const used = new Set(allKeys(d))
  for (let i = 1; ; i++) if (!used.has(`${prefix}${i}`)) return `${prefix}${i}`
}

export function newQuestion(d: Definition): Question {
  return { key: uniqueKey(d, 'q'), type: 'short_text', text: { en: '' }, required: false }
}

export function newSection(d: Definition): Section {
  const key = uniqueKey(d, 'section_')
  return { key, title: { en: '' }, questions: [] }
}

/** Questions that appear before (sectionIndex, questionIndex): the only valid show_if targets. */
export function earlierQuestions(d: Definition, si: number, qi: number): Question[] {
  const out: Question[] = []
  d.sections.forEach((s, i) => s.questions.forEach((q, j) => { if (i < si || (i === si && j < qi)) out.push(q) }))
  return out
}

/** Adjust a question when its type changes so the JSON keeps only fields that type uses. */
export function retype(q: Question, type: QType): Question {
  const next: Question = { key: q.key, type, text: q.text, required: q.required, show_if: q.show_if }
  if (isChoice(type)) next.options = q.options?.length ? q.options : [{ value: 'option_1', label: { en: '' } }]
  if (type === 'multi_choice' && q.max_selected) next.max_selected = q.max_selected
  if (type === 'rating') { next.min = q.min ?? 1; next.max = q.max ?? 5 }
  if (type === 'number') { if (q.min !== undefined) next.min = q.min; if (q.max !== undefined) next.max = q.max }
  if (!next.show_if) delete next.show_if
  return next
}

/** Rename a key and update every show_if that points at it. */
export function renameQuestion(d: Definition, from: string, to: string): Definition {
  return {
    ...d,
    sections: d.sections.map((s) => ({
      ...s,
      questions: s.questions.map((q) => ({
        ...q,
        key: q.key === from ? to : q.key,
        ...(q.show_if && q.show_if.question === from ? { show_if: { ...q.show_if, question: to } } : {}),
      })),
    })),
  }
}

export function move<T>(arr: T[], i: number, delta: number): T[] {
  const j = i + delta
  if (j < 0 || j >= arr.length) return arr
  const out = arr.slice(); [out[i], out[j]] = [out[j], out[i]]
  return out
}

export const setText = (t: I18nText, lang: Lang, v: string): I18nText => {
  const next = { ...t, [lang]: v }
  if (lang !== 'en' && !v) delete next[lang]
  return next
}
