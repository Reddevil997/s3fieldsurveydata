# Field Survey

Web app for surveyors in the field (surveys, recordings, Field Insights, location) with admin
roles that manage everything and work with the data from their own Claude app through a connector.

- Design: see the design plan; architecture decisions in `docs/adr/`.
- API: `docs/api/CONTRACT.md`; live docs at `/docs` on the API.
- Standards: `docs/ENGINEERING_STANDARDS.md`.
- How to use the app (admins and surveyors): `docs/USER_GUIDE.md`. Claude connector setup: `docs/CLAUDE_CONNECTOR.md`.

## Run locally for development

```bash
docker run -d --name pg -p 5432:5432 -e POSTGRES_PASSWORD=pg -e POSTGRES_DB=fieldsurvey postgis/postgis:17-3.5
cd backend && uv sync && uv run alembic upgrade head
FS_BOOTSTRAP_PASSWORD=admin12345 uv run python -m app.cli bootstrap
uv run uvicorn app.main:app --reload
cd ../web && npm install && npm run dev   # http://localhost:5173
```

## Deploy

See `docs/DEPLOY.md`.
