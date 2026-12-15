// Shapes from docs/api/CONTRACT.md as the admin screens consume them.
import type { User as SessionUser } from '../../lib/session'

export type Role = SessionUser['role']
export type Lang = 'en' | 'hi' | 'te'
export type User = SessionUser & { phone: string | null; status: 'active' | 'deactivated'; created_at: string }
export type Point = { lat: number; lng: number }

export type ClientConfig = {
  location_interval_seconds: number; live_position_refresh_seconds: number; auto_checkout_hour_local: number
  timezone: string; max_upload_bytes: number; recording_max_upload_bytes: number; upload_chunk_bytes: number; languages: string[]
}

export type Project = {
  id: string; name: string; brief: string; target_audience: string; goals: string; target_count: number
  respondent_fields: string[]; status: 'draft' | 'active' | 'closed'; created_at?: string
}
export type ProjectStats = { surveys_total: number; surveys_today: number; target_count: number; by_surveyor: { surveyor_id: string; full_name: string; count: number }[] }
export type Assignment = { id: string; surveyor: { id: string; full_name: string; username: string }; starts_on: string | null; ends_on: string | null; active: boolean }
export type DocumentItem = { id: string; title: string; tags: string[]; file: { id: string; filename: string; content_type: string; size_bytes: number }; created_at: string }

export type VersionStatus = 'draft' | 'pending_approval' | 'approved' | 'retired'
export type VersionSummary = { id: string; version: number; status: VersionStatus; frozen?: boolean; created_at?: string }
export type Questionnaire = { id: string; project_id: string; title: string; latest_version: VersionSummary | null; approved_version: VersionSummary | null; versions?: VersionSummary[] }
export type QuestionnaireVersion = {
  id: string; questionnaire_id: string; version: number; definition: Definition; status: VersionStatus
  source: 'manual' | 'claude' | null; notes: string | null; approved_by: string | null; approved_at: string | null; frozen: boolean
  rejection_reason?: string | null
}

// Questionnaire definition (docs/api/questionnaire-definition.md)
export type I18nText = { en: string; te?: string; hi?: string }
export type QType = 'single_choice' | 'multi_choice' | 'rating' | 'short_text' | 'long_text' | 'number'
export type ShowIf = { question: string; op: 'equals' | 'not_equals' | 'in' | 'includes' | 'gt' | 'lt'; value: unknown }
export type Question = {
  key: string; type: QType; text: I18nText; required?: boolean; options?: { value: string; label: I18nText }[]
  min?: number; max?: number; max_selected?: number; show_if?: ShowIf
}
export type Section = { key: string; title: I18nText; questions: Question[] }
export type Definition = { schema: 1; languages: Lang[]; sections: Section[] }

export type SurveySummary = {
  id: string; client_id: string; project_id: string; surveyor: { id: string; full_name: string }; respondent_code: string
  submitted_at: string; language: string; location: (Point & { accuracy_m?: number }) | null; flags: string[]
}
export type Transcript = { id?: string; status: string; provider?: string | null; language: string | null; segments: unknown; text: string | null; error?: string | null }
export type Recording = { id: string; file_id: string; duration_seconds: number | null; transcript: Transcript | null }
export type SurveyDetail = SurveySummary & {
  answers: Record<string, unknown>; questionnaire_version_id: string; insights_count: number; recordings: Recording[]
  respondent_profile?: Record<string, unknown> | null; started_at?: string
}
export type InsightEntry = {
  id: string; client_id: string; survey_id: string; author: { id: string; full_name: string; role: Role }; parent_id: string | null
  kind: 'note' | 'voice' | 'chat'; text: string | null; audio_file_id: string | null; transcript_status: string | null; transcript?: Transcript | null
  revision: number; deleted?: boolean
  attachments: { id: string; file_id: string; filename: string; content_type: string; caption: string | null }[]
  created_at: string; updated_at: string
}
export type Impression = {
  id: string; project_id: string; survey_id: string | null; scope: string; summary: string; structured?: unknown
  created_by?: { id: string; full_name: string } | null; via?: string
  reviewed_at?: string | null; reviewed_by?: { id: string; full_name: string } | null; created_at?: string
}
export type Revision = { revision: number; text: string | null; edited_by?: { id: string; full_name: string; role: string } | null; edited_at?: string }
export type LivePosition = { surveyor: { id: string; full_name: string }; lat: number; lng: number; recorded_at: string; accuracy_m: number | null; online: boolean; checked_in: boolean }
export type WorkDay = { id: string; day: string; checked_in_at: string; check_in_location: Point | null; checked_out_at: string | null; auto_closed: boolean }
export type History = { points: { lat: number; lng: number; recorded_at: string; source: string }[]; surveys: { id: string; lat: number; lng: number; submitted_at: string; project_id: string }[]; work_day: WorkDay | null }
export type Dashboard = { surveys_today: number; surveys_total: number; flagged_today?: number; active_projects: number; checked_in_now: number; unsynced_rejections: number; by_project: Record<string, unknown>[] }
export type AuditEntry = { id: string; actor_id: string | null; actor?: { id: string; full_name: string } | null; action: string; target_type: string; target_id: string | null; via: string; data: Record<string, unknown>; created_at: string }
