# ADR 0001: Architecture decisions for the first release

Date: 2026-12-16. Status: accepted.

1. **Layered modular monolith.** One FastAPI service; each business module (`app/modules/<name>`)
   has `domain.py` (rules, framework-free), `service.py` (use cases, transactions),
   `repository.py` (persistence) and `schemas.py` (API models). Routers (`app/api/v1`) and MCP
   tools (`app/mcp`) are controllers only. Enforced by `tests/unit/test_layering.py`.
2. **PostgreSQL 17 + PostGIS 3.5.** Geography points for locations and survey pins; GiST
   indexes documented next to each model with the query they serve.
3. **Full schema in one place** (`app/models`). Migrations stay linear: each pull request that
   changes the schema adds exactly one Alembic revision on top of the current head.
4. **Procrastinate** for background jobs (transcription, auto check-out) because it runs on
   PostgreSQL, so no Redis is hosted.
5. **Files on a local Docker volume** by default (`FS_STORAGE_BACKEND=local`), behind a storage
   interface that also supports any S3-compatible service (`s3`). MinIO was dropped because its
   official Docker images are no longer published on Docker Hub (pull denied, 16 Dec 2026).
6. **Declarative questionnaires.** Questions and branching are data; the server validates
   definitions and every submission; the client only interprets them to choose the next screen.
7. **Client-generated IDs as idempotency keys** for every offline-capable write, with
   `sync_receipts` recording accepted and rejected outcomes.
8. **Opaque session tokens** (SHA-256 digests stored, Argon2 password hashes); no JWT, so
   revocation on deactivation is immediate.
9. **Claude connector as a second thin client.** A remote MCP server in the same app calls the
   same services with `Actor(via="mcp")`. No Anthropic API key exists in the system.
10. **Soft deletes** for users, projects, surveys and insights so collected research data is never
    lost by accident; hard deletion of a respondent's data is a separate explicit operation.
11. **Web app only** (React + Vite PWA, Dexie outbox, Leaflet + OpenStreetMap); no native app.
