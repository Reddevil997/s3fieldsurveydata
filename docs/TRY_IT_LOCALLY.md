# Try the app on your laptop (Docker Desktop)

1. Install Docker Desktop and start it.
2. In a terminal:

```bash
git clone https://github.com/Reddevil997/s3fieldsurveydata.git
cd s3fieldsurveydata
cp .env.example .env
```

3. Edit `.env`: set `POSTGRES_PASSWORD`, `FS_FILE_URL_SECRET` and `FS_BOOTSTRAP_PASSWORD` to any
   values (at least 8 characters, letters and digits), set `FS_PUBLIC_BASE_URL=http://localhost`,
   and leave `FS_DOMAIN` empty.
4. Start it (the first build takes a few minutes):

```bash
docker compose up -d --build
```

5. Open http://localhost and log in as `superroot` with your `FS_BOOTSTRAP_PASSWORD`.
6. Create an Admin, Assistant Admin and a surveyor under **Users**; create a project, build and
   approve a questionnaire, and assign the surveyor.
7. Log in as the surveyor in another browser profile (or a private window) to collect surveys.
   Use your browser's device toolbar (F12, phone icon) to see the phone layout.

Location and microphone work on `http://localhost`. Phones on your Wi-Fi need HTTPS, so test
phones after deploying to the server with a domain (see `DEPLOY.md`).

Stop with `docker compose down` (data stays) or `docker compose down -v` (deletes all data).
