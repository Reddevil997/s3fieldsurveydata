# API contract v1

This is the agreed contract between the backend, the web app and the Claude connector. Backend
workstreams implement it exactly; the web app consumes it. Any change must be made here in the
same pull request and called out at the top of the PR description. The generated
`docs/api/openapi.json` (from FastAPI) is the machine-checked version.

## Conventions

- Base path `/v1`. JSON only, except file chunk uploads (`application/octet-stream`).
- Auth: `Authorization: Bearer <token>` from `POST /v1/auth/login`.
- Errors: `{"error": {"code", "message", "details": [{"field", "issue"}], "request_id"}}` with
  codes `bad_request`, `validation_failed` (422), `unauthenticated` (401), `forbidden` (403),
  `not_found` (404), `conflict` (409), `locked` (423).
- Lists: `?cursor=&limit=` (default 50, max 200) → `{"items": [...], "next_cursor": str|null}`.
- IDs are UUIDs; times are ISO 8601 with timezone; points are `{"lat": float, "lng": float}`.
- **Idempotency:** every write a surveyor can make offline carries `client_id` (UUID made on the
  device). Repeating the same request returns `200` with the same body as the first success
  (`201`). A rejected item is recorded and `GET /v1/sync/receipts` shows the reason.
- Permissions are enforced server-side. `GET /v1/auth/me` returns `allowed_actions` so the UI can
  hide what the user cannot do.

## Identity (done in foundation)

| Method | Path | Notes |
|---|---|---|
| POST | /auth/login | `{username,password}` → `{token,expires_at,user,allowed_actions}` |
| POST | /auth/logout | 204 |
| GET | /auth/me | `{user,allowed_actions}` |
| POST | /auth/change-password | `{current_password,new_password}` |
| GET | /users | `?role=&status=&q=` page of User |
| POST | /users | `{username,full_name,phone?,role,password,preferred_language}` |
| GET/PATCH/DELETE | /users/{id} | PATCH `{full_name?,phone?,preferred_language?}`; DELETE is soft |
| POST | /users/{id}/deactivate, /users/{id}/activate, /users/{id}/reset-password | |
| GET | /config | business configuration for clients (intervals, limits, languages), including Superroot's runtime settings |
| GET | /health | |

User: `{id,username,full_name,phone,role,status,must_change_password,preferred_language,created_at}`.

Account management rules (changed 16 Dec 2026, owner decision): Superroot, Admin and Assistant Admin
may each create, edit, deactivate, delete and reset the password of **Admin, Assistant Admin and
Surveyor** accounts (`users.manage_admins`, `users.manage_assistant_admins`,
`users.manage_surveyors` are in all three admin roles). Nobody manages a Superroot account or their
own account through `/users`; Superroot accounts come only from the bootstrap command.
`POST /users` and `reset-password` set `must_change_password: true`; clients must send such a user
to `POST /auth/change-password` before anything else, which clears it.

## Runtime settings (Superroot)

| Method | Path | Notes |
|---|---|---|
| GET | /settings | `{groups:[{key,label}], items:[SettingItem]}` |
| PATCH | /settings | `{changes:{key: value|null}}` → same as GET. `null` resets a key to the server default (.env) |

SettingItem: `{key,group,label,help,kind:"int"|"str"|"choice"|"languages"|"timezone"|"url",min,max,unit,
choices,secret,value,default,has_value,overridden}`. Secret items (`stt_api_key`) are write-only:
`value` and `default` are always `null`; an empty string in `changes` keeps the stored secret.

Rules (implemented in `app/modules/settings`): requires `settings.manage` (Superroot), else 403.
Editable keys: field operations (`location_interval_seconds`, `live_position_refresh_seconds`,
`auto_checkout_hour_local`, `timezone`, `location_retention_days`, `trail_distance_flag_meters`,
`languages`), security (`session_ttl_hours`, `login_max_failures`, `login_lockout_minutes`,
`password_min_length`), team targets (`surveyor_daily_target`, `surveyor_weekly_target`), transcription (`stt_provider`, `stt_api_key`, `stt_whisper_url`,
`stt_model`, `stt_timeout_seconds`) and uploads (`max_upload_bytes`, `recording_max_upload_bytes`,
`upload_chunk_bytes`). Any other key, a wrong type or an out-of-range value → 422 with
`details[].field` = the key. Cross-checks: chunk size ≤ recording size; `whisper` needs a URL;
`sarvam`/`google` need an API key. Overrides are stored in `app_settings` and apply to the next
request, background job and connector call without a restart; `/v1/config` reflects them.
Changes are audited as `settings.update` with the key names only.

## Projects and assignments (workstream: projects-questionnaires)

| Method | Path | Notes |
|---|---|---|
| GET | /projects | admins: all; surveyors: only assigned and active. `?status=&q=` |
| POST | /projects | `{name,brief,target_audience,goals,target_count,respondent_fields:[str]}` |
| GET/PATCH | /projects/{id} | PATCH also `status: draft|active|closed` |
| DELETE | /projects/{id} | superroot/admin only (soft) |
| GET | /projects/{id}/stats | `{surveys_total,surveys_today,target_count,by_surveyor:[{surveyor_id,full_name,count}]}` |
| GET | /projects/{id}/assignments | list `{id,surveyor:{id,full_name,username},starts_on,ends_on,active}` |
| POST | /projects/{id}/assignments | `{surveyor_ids:[uuid],starts_on?,ends_on?}` (adds; existing ignored) |
| DELETE | /projects/{id}/assignments/{surveyor_id} | |
| GET | /surveyors/{id}/projects | projects assigned to a surveyor |
| GET | /projects/{id}/documents | `{id,title,tags,file:{id,filename,content_type,size_bytes},created_at}` |
| POST | /projects/{id}/documents | `{title,tags:[str],file_id}` (file uploaded via /uploads) |
| PATCH/DELETE | /documents/{id} | PATCH `{title?,tags?}` |

Rules (implemented in `app/modules/projects`):
- Project: `{id,name,brief,target_audience,goals,target_count,respondent_fields,status,
  created_by_id,created_at,updated_at}`; new projects start as `draft`.
- A surveyor sees a project only when it is `active` and their assignment is active and within
  `starts_on`..`ends_on` (local date in the server timezone). Otherwise 404.
- `assignments`, `documents`, `questionnaires` and `/surveyors/{id}/projects` are pages
  (`?cursor=&limit=`). `POST /projects/{id}/assignments` returns the project's assignments page.
  Removing an assignment marks it `active:false`; posting the surveyor again re-activates it.
  Only active surveyor accounts can be assigned (422 otherwise).
- `GET /projects/{id}/documents?tag=` filters by tag. Tags are trimmed, lowercased, de-duplicated.
  `file_id` must be an existing stored file (422 otherwise). Documents carry `project_id`.
- `stats`, `assignments` and `documents` are admin-only; surveyors may call
  `/surveyors/{their own id}/projects`.

## Questionnaires (workstream: projects-questionnaires)

Definition format: see `questionnaire-definition.md`.

| Method | Path | Notes |
|---|---|---|
| GET | /projects/{id}/questionnaires | each with `latest_version` and `approved_version` summaries |
| POST | /projects/{id}/questionnaires | `{title,definition,source?:"manual"|"claude",notes?}` → creates v1 draft |
| GET | /questionnaires/{id} | with all versions |
| POST | /questionnaires/{id}/versions | `{definition,notes?,source?}` new draft version |
| PUT | /questionnaire-versions/{id} | edit a draft only: `{definition,notes?}` |
| POST | /questionnaire-versions/{id}/submit | draft → pending_approval |
| POST | /questionnaire-versions/{id}/approve | → approved; previous approved version of the same questionnaire → retired |
| POST | /questionnaire-versions/{id}/reject | `{reason}` → draft |
| GET | /questionnaire-versions/{id} | `{id,questionnaire_id,version,definition,status,source,notes,approved_by,approved_at,frozen}` |
| GET | /projects/{id}/active-questionnaire | surveyor view: the approved version (404 if none) |
| POST | /questionnaires/validate | `{definition}` → `{valid,errors:[{path,issue}]}` |

Rules (implemented in `app/modules/questionnaires`):
- A project has at most **one approved version at a time**, across all its questionnaires:
  approving a version retires every other approved version in the project. This is the version
  `active-questionnaire` returns and the only one surveyors may submit to.
- `approve` works from `draft` or `pending_approval`; `reject` only from `pending_approval` and
  appends `Rejected <time>: <reason>` to `notes`. Wrong state → 409 `conflict`.
- Only drafts that are not `frozen` can be edited (`PUT`); otherwise 409. Create a new version.
- An invalid definition → 422 with `details[].field` = `definition.<path>`.
- `source` defaults to `claude` when the caller came through the connector, else `manual`.
- Version: `{id,questionnaire_id,project_id,version,definition,status,source,notes,created_by,
  created_at,approved_by,approved_at,frozen}`. Questionnaire: `{id,project_id,title,created_at,
  latest_version,approved_version}` with summaries `{id,version,status,source,frozen,created_at,
  approved_at}`; `GET /questionnaires/{id}` adds `versions` (oldest first).
- Admin roles only, except `active-questionnaire` and `GET /questionnaire-versions/{id}`, which an
  assigned surveyor may read for the approved (or a frozen) version of an active project.
- For other modules (no commit; call inside your own transaction):
  `QuestionnaireService(session).approved_version(project_id)`,
  `.version_for_submission(version_id)`, `.mark_frozen(version_id)`;
  `ProjectService(session).is_assigned(project_id, surveyor_id, on=None)`.

## Surveys (workstream: surveys-locations)

| Method | Path | Notes |
|---|---|---|
| POST | /surveys | idempotent. `{client_id,project_id,questionnaire_version_id,respondent:{profile:{}},answers:{question_key:value},started_at,submitted_at,language,location?:{lat,lng,accuracy_m,mocked?}}` → `{id,client_id,respondent_code,flags,submitted_at}` |
| GET | /surveys | `?project_id=&surveyor_id=&from=&to=` page of SurveySummary |
| GET | /surveys/{id} | `{...summary, answers, questionnaire_version_id, respondent_profile, started_at, insights_count, recordings:[{id,file_id,duration_seconds,transcript:{status,language,segments,text}|null}]}` |
| DELETE | /surveys/{id} | superroot/admin only (soft) |
| GET | /sync/receipts | `?status=rejected` the caller's receipts `{client_id,item_type,status,server_id,error,created_at}` |
| POST | /sync/status | `{client_ids:[uuid]}` (max 500) → `[{client_id,status:"accepted"|"rejected"|"unknown",server_id,error}]` |

SurveySummary: `{id,client_id,project_id,surveyor:{id,full_name},respondent_code,submitted_at,language,location,flags}`.
The server re-validates answers against the definition (required questions, types, options, branching).

Survey rules (owned by `surveys/domain.py`):
- Only surveyors submit; they must have an active assignment covering the local day of `started_at`;
  the project must be `active`; the version must belong to the project and be the currently
  `approved` one (draft/pending/retired → 409). Submitting freezes the version.
- `respondent.profile` keys must be among the project's `respondent_fields`; values are scalars.
- `language` must be in the definition's `languages` and in `/v1/config` languages.
- `flags`: `no_location` (no position), `mock_location` (position marked `mocked`, or any trail
  point within ±30 min was mocked), `far_from_trail` (more than `trail_distance_flag_meters` from
  every trail point within ±30 min; not raised when there are no trail points in that window).
- Rejected submissions are stored as rejected receipts; resending the same `client_id` after
  fixing the problem retries it. A `client_id` used by another user or item type → 409.
- `GET /surveys`: admins see all; surveyors only their own. `from`/`to` are local dates.

## Locations and work days (workstream: surveys-locations)

| Method | Path | Notes |
|---|---|---|
| POST | /workdays/check-in | idempotent `{client_id,at,location:{lat,lng,accuracy_m}}` → WorkDay. Surveyors only. Checking in again on the same local day re-opens that day; older open days are auto-closed |
| POST | /workdays/check-out | idempotent `{client_id,at,location?}` → WorkDay; 409 when no day is open |
| GET | /workdays/current | surveyor's open work day or 404 |
| POST | /locations/batch | `{points:[{client_id,recorded_at,lat,lng,accuracy_m,source,mocked?}]}` (max 500; `source`: periodic|survey|check_in|check_out) → `{accepted:[client_id],duplicates:[client_id],rejected:[{client_id,error}]}`. Points are rejected for bad coordinates, more than 10 min in the future or older than 30 days |
| GET | /locations/live | admins: `[{surveyor:{id,full_name},lat,lng,recorded_at,accuracy_m,online:bool,checked_in:bool}]` (latest point of each active surveyor in the last 24 h; online = point received in last 2 × refresh interval) |
| GET | /locations/history | `?surveyor_id=&date=YYYY-MM-DD` → `{points:[{lat,lng,recorded_at,source}],surveys:[{id,lat,lng,submitted_at,project_id}],work_day}`; surveyors only themselves |
| GET | /locations/coverage | `?project_id=&surveyor_id=&from=&to=` (local dates, default last 7 days, max 31) → GeoJSON FeatureCollection: trail features (`properties.kind="trail"`, one LineString per surveyor per day) and survey pins (`kind="survey"`, with `survey_id`, `project_id`, `flags`) |

WorkDay: `{id,day,checked_in_at,check_in_location,checked_out_at,auto_closed}`.

## Field Insights and files (workstream: insights-files)

| Method | Path | Notes |
|---|---|---|
| POST | /uploads | idempotent start `{client_id,filename,content_type,total_bytes,purpose:"recording"|"attachment"|"voice_note"|"document"}` → `{upload_id,received_bytes,total_bytes,chunk_bytes,file_id}` (201; 200 on repeat with the current state) |
| GET | /uploads/{upload_id} | owner only: current `{upload_id,received_bytes,total_bytes,chunk_bytes,file_id}` (resume after app restart) |
| PUT | /uploads/{upload_id}?offset=N | body = raw bytes (≤ `chunk_bytes`); → `{received_bytes}`; wrong offset → 409 with `details:[{field:"received_bytes",issue:"<current>"}]` |
| POST | /uploads/{upload_id}/complete | → `{file_id}` (idempotent); 409 while bytes are missing |
| GET | /files/{file_id} | `{id,filename,content_type,size_bytes,sha256,created_at}` (permission-checked) |
| GET | /files/{file_id}/url | → `{url,expires_at}` short-lived signed link to `/files/{id}/download` (permission-checked) |
| GET | /files/{file_id}/download?token=… | no bearer token (usable by `<audio>`/`<img>`); streams the file; supports a single `Range` (206/416) |
| GET | /surveys/{id}/insights | plain list (not paged), oldest first, threaded by `parent_id`. Survey's surveyor or admins; others 404 |
| POST | /surveys/{id}/insights | idempotent `{client_id,kind:"note"|"voice"|"chat",text?,audio_file_id?,parent_id?,attachments:[{client_id,file_id,caption?}]}` → InsightEntry (201/200). The survey's surveyor posts entries and replies; admins may only reply (`parent_id` required) |
| PATCH | /insights/{id} | `{text}` (author only; every edit adds a revision) |
| DELETE | /insights/{id} | author or admin (soft). A deleted entry with replies stays as a placeholder (`deleted:true`, empty text, no attachments) |
| GET | /insights/{id}/revisions | `[{revision,text,edited_by:{id,full_name,role},edited_at}]`, revision 1 = original text |
| POST | /insights/{id}/attachments | idempotent `{client_id,file_id,caption?}` (entry author only) → Attachment |
| DELETE | /attachments/{id} | entry author or admin |

Upload rules: content types per purpose (recording/voice_note: audio, incl. `video/webm`/`video/mp4`
from MediaRecorder; document: PDF/Office/text/images; attachment: those plus audio/video). Size
limits: `recording_max_upload_bytes` for recordings, `max_upload_bytes` otherwise (see `/v1/config`).
Who can read a file: admins; the uploader; the surveyor whose survey the file is linked to (insight
attachment, voice note, recording); surveyors actively assigned to a project that lists it as a
document. A `file_id` can be linked (insight, attachment, recording) only by its uploader and only if
it was uploaded with the matching purpose.

InsightEntry: `{id,client_id,survey_id,author:{id,full_name,role},parent_id,kind,text,audio_file_id,transcript_status,transcript:{id,status,language,text}|null,revision,deleted,attachments:[Attachment],created_at,updated_at}`.
Attachment: `{id,client_id,entry_id,file_id,filename,content_type,size_bytes,caption,created_at}`.
Rules: note/chat need text unless attachments are given; voice needs `audio_file_id` (uploaded as
`voice_note`); attachments must be uploaded as `attachment`; max 20 attachments per entry; text ≤ 20000.
Rejected offline writes (insight, attachment, recording) are recorded as sync receipts; a later
successful retry with the same `client_id` replaces the rejection.

## Recordings, transcripts, impressions (workstream: recordings-impressions)

| Method | Path | Notes |
|---|---|---|
| POST | /surveys/{id}/recordings | idempotent `{client_id,file_id,duration_seconds?,started_at?}` → Recording (201/200); survey's surveyor only; file uploaded as `recording`; queues transcription |
| GET | /surveys/{id}/recordings | `[Recording]` (survey's surveyor or admins) |
| GET | /transcripts/{id} | Transcript (survey's surveyor or admins) |
| POST | /transcripts/{id}/retry | admins; re-queues (409 while a transcription is in progress, unless stuck > 30 min) |
| GET | /impressions | admins; `?project_id=&survey_id=&reviewed=true|false` page of Impression |
| GET | /impressions/{id} | admins |
| POST | /impressions | admins `{project_id,survey_id?,scope:"survey"|"project",summary,structured?}`; survey scope needs a survey of that project; project scope must not carry `survey_id`. `via` comes from the caller (`app` or `mcp`) |
| POST | /impressions/{id}/review | admins; marks reviewed by caller (first review is kept) |

Recording: `{id,client_id,survey_id,file_id,duration_seconds,started_at,created_at,transcript:Transcript}`.
Transcript: `{id,status:"pending"|"done"|"failed"|"disabled",provider,language,segments:[{speaker,start,end,text}],text,error,source:{type:"recording"|"voice_note",id,survey_id},updated_at}`.
Impression: `{id,project_id,survey_id,scope,summary,structured,created_by:{id,full_name},via,reviewed_by:{id,full_name}|null,reviewed_at,created_at}`.
Transcription runs in the worker (Procrastinate periodic task every minute) with the provider in
`FS_STT_PROVIDER` (`none` → `disabled`, `sarvam`, `google`, `whisper` via `FS_STT_WHISPER_URL`).

## Dashboard and exports (workstream: surveys-locations)

| Method | Path | Notes |
|---|---|---|
| GET | /dashboard | admins: `{surveys_today,surveys_total,flagged_today,active_projects,checked_in_now,unsynced_rejections,by_project:[{project_id,name,status,target_count,surveys_total,surveys_today}]}` (unsynced_rejections = rejected receipts in the last 7 days; by_project lists draft and active projects) |
| POST | /exports | `{project_id,from?,to?,format:"xlsx"|"csv"}` → `{file_id,filename,rows}` (synchronous; download via `/files/{file_id}/url`). One row per survey: survey/surveyor/time/location/flags columns, `respondent.<field>` columns, then one column per question key; text starting with = + - @ is prefixed with `'` |
| GET | /audit | superroot only. `?actor_id=&action=(prefix)&target_type=&target_id=` page of `{id,actor:{id,full_name}|null,action,target_type,target_id,via,data,created_at}` |

## Team performance and attendance

| Method | Path | Notes |
|---|---|---|
| GET | /team/performance | `?from=&to=&project_id=` (local dates, optional; default all time) → `{today,week_start,from,to,project_id,targets:{daily,weekly},ranking_rule,items:[PerformanceRow]}` ranked |
| GET | /attendance | `?from=&to=&surveyor_id=` (default: 1st of this month → today; at most 93 days) → `{from,to,items:[AttendanceRow],summary:[AttendanceSummary]}` |
| POST | /attendance/export | `{from,to,surveyor_id?,format:"xlsx"|"csv"}` (at most 366 days) → `{file_id,filename,rows}`; download via `/files/{file_id}/url` |

PerformanceRow: `{rank,surveyor:{id,full_name,username,status},surveys_today,surveys_week,surveys_total,
valid_total,flagged,rejected,today_target_pct,week_target_pct,total_target,total_target_pct,days_worked,
hours_in_field,avg_surveys_per_day,first_check_in_at,last_check_in_at,checked_in_today_at}`.
AttendanceRow: `{id,day,surveyor:{id,full_name,username},checked_in_at,check_in_location:{lat,lng}|null,
checked_out_at,check_out_location,auto_closed,status:"in_field"|"checked_out"|"auto_closed",hours,surveys}`.
AttendanceSummary: `{surveyor,days_present,total_hours,average_hours_per_day,days_not_checked_out,surveys}`.

Rules (implemented in `app/modules/team/domain.py`):
- Performance needs `surveys.view_all`; attendance needs `locations.view_all`; the export also needs
  `exports.create` (all three admin roles). Surveyors get 403.
- `surveys_today` and `surveys_week` (Monday–Sunday, server timezone) are always current;
  `surveys_total`, `flagged` (surveys with any flag), `rejected` (survey submissions with a rejected
  sync receipt, i.e. not yet fixed and resent), days and hours follow `from`/`to`; survey counts
  also follow `project_id`. Deleted surveys are not counted. `valid_total = surveys_total - flagged`.
- Hours of a work day = check-out − check-in; a day still open counts until now; auto-closed days
  end at the configured check-out hour.
- Targets come from the Superroot settings `surveyor_daily_target` and `surveyor_weekly_target`
  (0 = none → `null` percentages). `total_target = daily target × days_worked`.
- Ranking: most `valid_total` first; ties: fewer `rejected`, then more `hours_in_field`; rows equal on
  all three share a rank. Surveyors with no activity are listed only while active.
- The export has one row per work day (local times, coordinates and a map link for both places,
  hours, status, surveys) and, in xlsx, a `Summary` sheet per surveyor. Audited as `attendance.export`.

## Claude connector (workstream: mcp-connector)

Remote MCP server mounted at `/mcp` (streamable HTTP) with OAuth 2.1 (authorization code + PKCE,
dynamic client registration) where the authorize page is the app's own username/password login.
Only admin roles may authorize. Tools call the same application services as the routes above with
`Actor(via="mcp")`. Anything Claude writes is a draft (questionnaire drafts) or reviewable
(impressions).

Endpoints (served at the site root, not under `/v1`; OAuth errors use RFC 6749
`{"error","error_description"}` instead of the app error structure, because OAuth clients expect it):

| Method | Path | Notes |
|---|---|---|
| GET | /.well-known/oauth-protected-resource[/mcp] | RFC 9728: `{resource:"<base>/mcp",authorization_servers:["<base>"],scopes_supported:["fieldsurvey"]}` |
| GET | /.well-known/oauth-authorization-server | RFC 8414 metadata (S256 only, grants `authorization_code`, `refresh_token`) |
| POST | /oauth/register | RFC 7591 JSON `{redirect_uris,client_name?,token_endpoint_auth_method?:"none"|"client_secret_post"|"client_secret_basic"}` → 201 `{client_id,client_secret?,...}`. Redirect URIs: https, or http on localhost only |
| GET | /oauth/authorize | `response_type=code&client_id&redirect_uri&code_challenge&code_challenge_method=S256&state&scope?&resource?` → HTML sign-in form. Unknown client or unregistered redirect_uri → 400 page (never redirected) |
| POST | /oauth/authorize | form with the same fields plus `username,password` → 302 to `redirect_uri?code&state&iss`; wrong password, locked account, surveyor account or temporary password → form again with 401 |
| POST | /oauth/token | form. `authorization_code` (`code,redirect_uri,client_id,code_verifier`) or `refresh_token` (rotating). → `{access_token,token_type:"Bearer",expires_in,refresh_token,scope}`. Codes: single use, 5 min; a replayed code revokes its refresh tokens |
| POST | /oauth/revoke | RFC 7009 form `{token,client_id}` → 200 |
| POST/GET/DELETE | /mcp | MCP streamable HTTP (stateless, JSON responses). 401 with `WWW-Authenticate: Bearer resource_metadata=...` without a valid connector token |

Access tokens are app sessions with `client="mcp"` (1 hour, `FS_MCP_ACCESS_TOKEN_TTL_SECONDS`);
refresh tokens last 30 days (`FS_MCP_REFRESH_TOKEN_TTL_DAYS`). Web session tokens are not accepted
at `/mcp`. Deactivating or deleting a user stops their connector on the next call and refresh.
The issuer and resource URLs come from `FS_PUBLIC_BASE_URL`, which must be the public https address.

Tools (each calls the same service as the matching route above, so permissions are identical):

- Identity: `whoami`, `list_users`, `get_user`.
- Projects: `list_projects`, `get_project`, `get_project_stats`, `list_project_assignments`,
  `list_documents`, `read_document_text` (`{file_id,offset?,max_chars?}` →
  `{file,supported,note,text,offset,total_chars,next_offset}`; txt/md/csv/docx, PDFs best effort).
- Questionnaires: `questionnaire_format`, `validate_questionnaire`, `list_questionnaires`,
  `get_questionnaire`, `get_questionnaire_version`, `create_questionnaire_draft`,
  `add_questionnaire_version_draft`, `edit_questionnaire_draft` (drafts only, `source="claude"`;
  no submit/approve/delete tools).
- Fieldwork: `list_surveys`, `get_survey` (answers, respondent profile, recordings with transcripts),
  `get_dashboard`, `get_live_positions` (`{items}`), `get_location_history`,
  `get_location_coverage_summary` (`{days:[{surveyor_id,surveyor_name,day,trail_points,distance_km,
  surveys,flagged_surveys,bbox}],totals}`; condensed from `/locations/coverage`).
- Insights and impressions: `get_field_insights` (`{items}`), `list_recordings` (`{items}`),
  `get_transcript`, `list_impressions`, `save_impression` (`{project_id,scope,summary,survey_id?,structured?}`;
  stored with `via="mcp"`, unreviewed until an admin reviews it).
