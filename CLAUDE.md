# Rules for Claude in this repository

- Follow docs/ENGINEERING_STANDARDS.md for every change. They are mandatory.
- Architecture: docs/adr/. API contract: docs/api/CONTRACT.md. Questionnaire format:
  docs/api/questionnaire-definition.md. Change the contract doc in the same PR as the code.
- Backend layout per module: domain.py (no fastapi/sqlalchemy imports), service.py (one
  transaction per use case, permission checks via Actor), repository.py, schemas.py.
  Routers in app/api/v1 only call services. Register a router with one line in app/api/v1/router.py.
- Schema changes: edit app/models, then `uv run alembic revision --autogenerate -m "..."`.
  One migration per PR, on top of the current head. Never edit an existing migration.
- Tests: `cd backend && uv run pytest -q` needs PostGIS on localhost:5432 (user postgres,
  password pg), e.g. `docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=pg postgis/postgis:17-3.5`.
  Every rule gets a unit test; every workflow an integration test.
- Web: `cd web && npm run lint && npm run build`. The web app never decides business outcomes:
  it reads `allowed_actions`, `/v1/config` and server responses.
- Do not touch modules owned by another workstream except the one-line router registration.
