// Admin-area UI strings in English, Hindi and Telugu. Missing hi/te keys fall back to English.
import { useSession } from '../lib/session'

const en = {
  dashboard: 'Dashboard', users: 'Users', projects: 'Projects', approvals: 'Approvals', surveys: 'Surveys',
  map: 'Map', exports: 'Exports', audit: 'Audit log',
  save: 'Save', cancel: 'Cancel', create: 'Create', edit: 'Edit', delete: 'Delete', search: 'Search',
  more: 'Load more', refresh: 'Refresh', open: 'Open', back: 'Back', add: 'Add', remove: 'Remove', all: 'All',
  confirm_delete: 'Delete this item? This cannot be undone from the app.', none: 'Nothing here yet.',
  saved: 'Saved.', name: 'Name', status: 'Status', role: 'Role', phone: 'Phone', language: 'Language',
  created: 'Created', actions: 'Actions', full_name: 'Full name', username: 'Username', password: 'Password',
  new_user: 'New user', deactivate: 'Deactivate', activate: 'Activate', reset_password: 'Reset password',
  new_password: 'New password', must_change_password: 'Must change password',
  surveys_today: 'Surveys today', surveys_total: 'Surveys total', active_projects: 'Active projects',
  checked_in_now: 'Checked in now', unsynced_rejections: 'Rejected sync items', by_project: 'By project',
  new_project: 'New project', brief: 'Brief', target_audience: 'Target audience', goals: 'Goals',
  target_count: 'Target count', respondent_fields: 'Respondent fields (comma separated)',
  stats: 'Progress', by_surveyor: 'By surveyor', count: 'Count',
  assignments: 'Assigned surveyors', assign: 'Assign', starts_on: 'Starts on', ends_on: 'Ends on', active: 'Active',
  documents: 'Documents', title: 'Title', tags: 'Tags (comma separated)', file: 'File', upload: 'Upload',
  uploading: 'Uploading…',
  questionnaires: 'Questionnaires', new_questionnaire: 'New questionnaire', version: 'Version',
  latest: 'Latest', approved: 'Approved', notes: 'Notes', source: 'Source',
  builder: 'Questionnaire builder', section: 'Section', add_section: 'Add section', add_question: 'Add question',
  key: 'Key', type: 'Type', required: 'Required', text: 'Text', options: 'Options', add_option: 'Add option',
  value: 'Value', label: 'Label', min: 'Min', max: 'Max', max_selected: 'Max selected',
  show_if: 'Show only if', always: 'Always shown', question: 'Question', op: 'Condition',
  validate: 'Validate', valid: 'Definition is valid.', save_draft: 'Save draft', new_version: 'Save as new version',
  submit_approval: 'Submit for approval', approve: 'Approve', reject: 'Reject', reason: 'Reason',
  json: 'JSON', visual: 'Visual', move_up: 'Up', move_down: 'Down', frozen: 'Frozen (used by surveys)',
  pending_approvals: 'Waiting for approval', read_only: 'This version is not a draft, so it is read-only.',
  project: 'Project', surveyor: 'Surveyor', from: 'From', to: 'To', respondent: 'Respondent',
  submitted: 'Submitted', flags: 'Flags', location: 'Location', answers: 'Answers', recordings: 'Recordings',
  transcript: 'Transcript', retry: 'Retry transcription', insights: 'Field Insights', reply: 'Reply',
  write_reply: 'Write a reply…', send: 'Send', revisions: 'Revisions', impressions: 'Impressions',
  reviewed: 'Reviewed', mark_reviewed: 'Mark reviewed', attachments: 'Attachments', no_location: 'No location',
  live: 'Live', history: 'History by date', coverage: 'Coverage', date: 'Date', online: 'Online',
  offline: 'Offline', checked_in: 'Checked in', last_seen: 'Last seen', accuracy: 'Accuracy (m)',
  work_day: 'Work day', check_in: 'Check-in', check_out: 'Check-out', auto_closed: 'auto-closed',
  points: 'Trail points', format: 'Format', export: 'Create export', download: 'Download',
  actor: 'Actor', action: 'Action', target: 'Target', via: 'Via', time: 'Time', details: 'Details',
  choose: 'Choose…', deleted_entry: 'This entry was deleted.', admins_reply_only: 'Admins can reply to the surveyor\'s entries.',
  flagged_today: 'Flagged today', rows: 'rows',
  temp_password: 'Temporary password', temp_password_for: 'Temporary password for', generate: 'Generate',
  copy: 'Copy', close: 'Close',
  temp_password_hint: 'Give this password to the person privately. At their next login the app asks them to choose their own.',
  reset_hint: 'The person is signed out everywhere and must choose a new password at their next login.',
  settings: 'Settings', connect_claude: 'Connect Claude', reset_default: 'Use default', default_value: 'Default',
  changed_from_default: 'changed', secret_set: 'A key is saved. Type a new one to replace it.', secret_unset: 'No key saved.',
  save_changes: 'Save changes', no_changes: 'No changes to save.', getting_started: 'Getting started',
  review_queue: 'Impressions to review', survey: 'Survey', not_available: 'This part of the server is not available yet.',
}
export type AdminKey = keyof typeof en
type Partial = { [K in AdminKey]?: string }

const hi: Partial = {
  dashboard: 'डैशबोर्ड', users: 'उपयोगकर्ता', projects: 'प्रोजेक्ट', approvals: 'स्वीकृतियाँ', surveys: 'सर्वे',
  map: 'नक्शा', exports: 'निर्यात', audit: 'ऑडिट लॉग', save: 'सहेजें', cancel: 'रद्द करें', create: 'बनाएँ',
  edit: 'संपादित करें', delete: 'हटाएँ', search: 'खोजें', more: 'और दिखाएँ', refresh: 'ताज़ा करें', open: 'खोलें',
  back: 'वापस', add: 'जोड़ें', remove: 'हटाएँ', all: 'सभी', none: 'अभी यहाँ कुछ नहीं है।', saved: 'सहेजा गया।',
  name: 'नाम', status: 'स्थिति', role: 'भूमिका', phone: 'फ़ोन', language: 'भाषा', full_name: 'पूरा नाम',
  username: 'उपयोगकर्ता नाम', password: 'पासवर्ड', new_user: 'नया उपयोगकर्ता', deactivate: 'निष्क्रिय करें',
  activate: 'सक्रिय करें', reset_password: 'पासवर्ड रीसेट करें', new_password: 'नया पासवर्ड',
  surveys_today: 'आज के सर्वे', surveys_total: 'कुल सर्वे', active_projects: 'सक्रिय प्रोजेक्ट',
  checked_in_now: 'अभी चेक-इन', new_project: 'नया प्रोजेक्ट', documents: 'दस्तावेज़', upload: 'अपलोड करें',
  questionnaires: 'प्रश्नावली', approve: 'स्वीकृत करें', reject: 'अस्वीकार करें', reason: 'कारण',
  project: 'प्रोजेक्ट', surveyor: 'सर्वेयर', from: 'से', to: 'तक', respondent: 'उत्तरदाता', answers: 'उत्तर',
  recordings: 'रिकॉर्डिंग', transcript: 'ट्रांसक्रिप्ट', insights: 'फ़ील्ड इनसाइट्स', reply: 'जवाब दें',
  send: 'भेजें', impressions: 'प्रभाव', live: 'लाइव', history: 'तारीख अनुसार इतिहास', coverage: 'कवरेज',
  date: 'तारीख', online: 'ऑनलाइन', offline: 'ऑफ़लाइन', export: 'निर्यात बनाएँ', download: 'डाउनलोड',
  assignments: 'नियुक्त सर्वेयर', assign: 'नियुक्त करें', submit_approval: 'स्वीकृति के लिए भेजें',
}

const te: Partial = {
  dashboard: 'డాష్‌బోర్డ్', users: 'వినియోగదారులు', projects: 'ప్రాజెక్టులు', approvals: 'ఆమోదాలు',
  surveys: 'సర్వేలు', map: 'మ్యాప్', exports: 'ఎగుమతులు', audit: 'ఆడిట్ లాగ్', save: 'సేవ్ చేయండి',
  cancel: 'రద్దు చేయండి', create: 'సృష్టించండి', edit: 'సవరించండి', delete: 'తొలగించండి', search: 'వెతకండి',
  more: 'మరిన్ని', refresh: 'రిఫ్రెష్', open: 'తెరవండి', back: 'వెనక్కి', add: 'జోడించండి', remove: 'తీసివేయండి',
  all: 'అన్నీ', none: 'ఇక్కడ ఇంకా ఏమీ లేదు.', saved: 'సేవ్ అయింది.', name: 'పేరు', status: 'స్థితి',
  role: 'పాత్ర', phone: 'ఫోన్', language: 'భాష', full_name: 'పూర్తి పేరు', username: 'వినియోగదారు పేరు',
  password: 'పాస్‌వర్డ్', new_user: 'కొత్త వినియోగదారు', deactivate: 'నిష్క్రియం చేయండి',
  activate: 'సక్రియం చేయండి', reset_password: 'పాస్‌వర్డ్ రీసెట్', new_password: 'కొత్త పాస్‌వర్డ్',
  surveys_today: 'ఈరోజు సర్వేలు', surveys_total: 'మొత్తం సర్వేలు', active_projects: 'సక్రియ ప్రాజెక్టులు',
  checked_in_now: 'ఇప్పుడు చెక్-ఇన్', new_project: 'కొత్త ప్రాజెక్ట్', documents: 'పత్రాలు', upload: 'అప్‌లోడ్',
  questionnaires: 'ప్రశ్నావళులు', approve: 'ఆమోదించండి', reject: 'తిరస్కరించండి', reason: 'కారణం',
  project: 'ప్రాజెక్ట్', surveyor: 'సర్వేయర్', from: 'నుండి', to: 'వరకు', respondent: 'ప్రతివాది',
  answers: 'సమాధానాలు', recordings: 'రికార్డింగ్‌లు', transcript: 'ట్రాన్స్క్రిప్ట్', insights: 'ఫీల్డ్ ఇన్‌సైట్స్',
  reply: 'జవాబు', send: 'పంపండి', impressions: 'అభిప్రాయాలు', live: 'లైవ్', history: 'తేదీ వారీ చరిత్ర',
  coverage: 'కవరేజ్', date: 'తేదీ', online: 'ఆన్‌లైన్', offline: 'ఆఫ్‌లైన్', export: 'ఎగుమతి చేయండి',
  download: 'డౌన్‌లోడ్', assignments: 'కేటాయించిన సర్వేయర్లు', assign: 'కేటాయించండి',
  submit_approval: 'ఆమోదానికి పంపండి',
}

const dicts: Record<string, Partial> = { en, hi, te }

export function useAT() {
  const { me } = useSession()
  const lang = localStorage.getItem('fs.lang') || me?.user.preferred_language || 'en'
  return (k: AdminKey) => dicts[lang]?.[k] ?? en[k]
}
