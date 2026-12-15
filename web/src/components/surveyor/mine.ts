// Surveys submitted from this device, kept locally so "My submissions" works offline.
export type MySurvey = { client_id: string; project_id: string; project_name: string; submitted_at: string; respondent_label: string; recording_upload_id?: string }

const KEY = 'fs.mySurveys'
export const mySurveys = (): MySurvey[] => { try { return JSON.parse(localStorage.getItem(KEY) || '[]') } catch { return [] } }
export function addMySurvey(s: MySurvey) {
  const all = [s, ...mySurveys().filter((x) => x.client_id !== s.client_id)].slice(0, 500)
  localStorage.setItem(KEY, JSON.stringify(all))
}
export const findMySurvey = (client_id: string) => mySurveys().find((s) => s.client_id === client_id)
