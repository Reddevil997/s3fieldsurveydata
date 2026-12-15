# Parallel workstreams for the first release (16 Dec 2026)

Deadline: everything merged to `main` by **06:15 IST (00:45 UTC)**; the integrator then runs the
full Docker stack end to end and writes the deployment guide by 07:00 IST.
The owner has waived human review: each workstream merges its own PR after its checks pass.

## Rules for every workstream

1. Clone `Reddevil997/s3fieldsurveydata`, read `CLAUDE.md`, `docs/ENGINEERING_STANDARDS.md`,
   `docs/adr/0001-architecture.md`, `docs/api/CONTRACT.md`.
2. Work on your branch only. Touch only your own files listed below, plus one-line additions in
   `backend/app/api/v1/router.py` (backend) or the route list in `web/src/App.tsx` (web).
3. The schema in `backend/app/models` is complete. Avoid schema changes. If one is unavoidable,
   add exactly one Alembic revision whose `down_revision` is the current head on `main` at merge
   time, and note it at the top of the PR.
4. Implement the contract in `docs/api/CONTRACT.md` exactly. If it must change, edit the doc in
   the same PR and put "CONTRACT CHANGE" at the top of the PR body.
5. Backend: domain rules in `domain.py` with unit tests; one integration test per workflow in
   `backend/tests/integration/`; `uv run ruff check . && uv run pytest -q` must pass (PostGIS on
   localhost:5432, password `pg`). Web: `npm run lint && npm run build` must pass.
6. Merge often: open a PR to `main` as soon as a usable slice works, rebase on `main`, rerun the
   checks, squash-merge it yourself, then continue on a fresh branch. Small PRs beat one big one.
7. When finished, report in your thread what is merged, what is not, and any contract changes.

## 1. Backend: projects, assignments, documents, questionnaires
Branch `feature/projects-questionnaires`. Files: `backend/app/modules/projects/*`,
`backend/app/modules/questionnaires/*`, `backend/app/api/v1/projects.py`,
`backend/app/api/v1/questionnaires.py`, tests. Contract sections "Projects and assignments" and
"Questionnaires". Questionnaire definition validation (docs/api/questionnaire-definition.md) lives
in `questionnaires/domain.py` and must expose `validate_definition(defn) -> list[errors]` and
`validate_answers(defn, answers) -> list[errors]` (used by the surveys workstream; write these two
first and merge them within the first hour). Documents use `file_id` from the uploads API (insights
workstream); accept any existing `stored_files` id. Approval by any of the three admin roles;
approving retires the previous approved version; a version becomes `frozen` when the first survey
uses it (set by surveys workstream through a service method `mark_frozen(version_id)`).

## 2. Backend: surveys, sync, work days, locations, dashboard, exports, audit
Branch `feature/surveys-locations`. Files: `backend/app/modules/{surveys,locations,sync,exports}/*`,
routers `surveys.py`, `locations.py`, `sync.py`, `dashboard.py`, `exports.py`, `audit.py`, tests.
Idempotency via `app/core/idempotency.py`. Survey submit re-validates answers with
`questionnaires.domain.validate_answers` (if not merged yet, write against that signature).
Surveyors may only submit to projects they are actively assigned to and only to the currently
approved version. Flags: `far_from_trail` (survey point more than `trail_distance_flag_meters` from
every trail point within ±30 min), `mock_location`, `no_location`. Live/history/coverage with PostGIS.
Auto check-out at `auto_checkout_hour_local` via a Procrastinate periodic task in
`app/jobs/tasks.py` (append only). Exports: xlsx (openpyxl) and csv with one row per survey and one
column per question key, stored through the storage service from workstream 3 (or returned inline
as a download if storage is not merged yet).

## 3. Backend: uploads and storage, Field Insights, recordings, transcription, impressions
Branch `feature/insights-recordings`. Files: `backend/app/core/storage.py` (local-disk backend, the
production default on a Docker volume, plus an optional S3-compatible backend via boto3, chosen by
`FS_STORAGE_BACKEND`; downloads of local files go through a signed, expiring `/v1/files/{id}/download?token=` route), `backend/app/modules/{insights,recordings,impressions}/*`,
routers `uploads.py`, `insights.py`, `recordings.py`, `impressions.py`, tests. Write the storage and
uploads slice first and merge within the first hour (others depend on `file_id`). Transcription:
pluggable provider interface in `recordings/stt.py` with adapters `none` (marks `disabled`),
`sarvam`, `google`, `whisper` (HTTP to a self-hosted whisper server URL); a Procrastinate task
transcribes recordings and voice notes; keys come from settings. Field Insights: entries, threaded
replies, revisions on every edit, attachments; surveyors see/edit only their own surveys' insights;
admins can read all and reply.

## 4. Claude connector (MCP)
Branch `feature/mcp-connector`. Files: `backend/app/mcp/*`, `backend/app/api/v1/oauth.py`, tests.
Remote MCP server with the official `mcp` Python SDK, streamable HTTP, mounted at `/mcp` in
`app/main.py` (one-line change allowed). OAuth 2.1 authorization server inside the app:
`/.well-known/oauth-authorization-server`, `/.well-known/oauth-protected-resource`, dynamic client
registration, `/oauth/authorize` (simple HTML login form with app username/password; admin roles
only), `/oauth/token` with PKCE; access tokens are app sessions with `client="mcp"` and the actor
gets `via="mcp"`. Tools (call services, never repositories): list/get users and projects, project
stats, list/get surveys with answers, insights, transcripts, location coverage summary, create
questionnaire draft (validated, status draft), save impression, list documents and read document
text (txt/pdf/docx best effort). Start with plumbing + identity/project tools, then add tools as
other workstreams merge (rebase on main every 45 minutes).

## 5. Web: admin screens
Branch `feature/web-admin`. Files: `web/src/pages/admin/*`, `web/src/components/admin/*`, strings
in `web/src/i18n`. Screens: dashboard, users (create/edit/deactivate/delete/reset password),
projects (create/edit, assignments, documents), questionnaire builder with branching and
approval queue, surveys list and detail (answers, recordings with transcript, Field Insights thread
with replies, impressions), map (live positions refreshed per `/v1/config`, history by date with
trail and survey pins, coverage), exports, audit log (superroot). Use only `web/src/lib/api.ts`;
show/hide by `allowed_actions`. Code against the contract even if a backend slice is not merged.

## 6. Web: surveyor screens and offline
Branch `feature/web-surveyor`. Files: `web/src/pages/surveyor/*`, `web/src/components/surveyor/*`,
`web/src/lib/{location,recorder,uploader}.ts`, extend `web/src/lib/outbox.ts` if needed.
Screens: Start day (location permission once, check-in), project list, survey runner that
interprets the questionnaire definition (branching via `show_if`, Telugu/Hindi/English), optional
audio recording (MediaRecorder) stored in IndexedDB and uploaded in chunks via `/v1/uploads`,
submit through the outbox, Field Insights (notes, voice notes, chat entries, photo/file
attachments, editing), my submissions with sync state and rejected items, End day. Location points
every `location_interval_seconds` while open, batched through the outbox. Unsynced counter and last
sync time always visible.
