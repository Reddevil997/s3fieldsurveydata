# Deploying Field Survey on your server

Everything runs with Docker Compose on one Linux server: PostgreSQL with PostGIS, the API, a
background worker, and Caddy, which serves the web app and gets an HTTPS certificate automatically.

## 1. Server requirements

- Ubuntu 22.04 or 24.04 (any Linux with Docker works), 2 vCPU, 4 GB RAM, 100 GB disk to start.
- A domain name (for example `survey.yourcompany.in`) with an **A record** pointing to the
  server's public IP. HTTPS and the Claude connector need it.
- Ports **80 and 443** open to the internet.

## 2. Install Docker

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # log out and back in
```

## 3. Get the code and configure

```bash
git clone https://github.com/Reddevil997/s3fieldsurveydata.git
cd s3fieldsurveydata
cp .env.example .env
nano .env
```

Set at least:

| Variable | Value |
|---|---|
| `POSTGRES_PASSWORD` | a long random password |
| `FS_DOMAIN` | your domain, e.g. `survey.yourcompany.in` |
| `FS_PUBLIC_BASE_URL` | `https://` + your domain |
| `FS_BOOTSTRAP_PASSWORD` | the first Superroot password (change it after first login) |
| `FS_FILE_URL_SECRET` | a long random value (signs file download links) |
| `FS_STT_PROVIDER` | `none` (default), `sarvam` (short clips, needs `FS_STT_API_KEY`), `google` (files up to about 10 MB, needs `FS_STT_API_KEY`) or `whisper` (`FS_STT_WHISPER_URL` of a self-hosted OpenAI-compatible Whisper server; best for long Telugu and Hindi interviews) |

Business settings (intervals, languages, password rules, transcription, upload limits) can also be
changed by Superroot in the app under **Settings**. Values saved there override `.env` without a restart.

No domain yet? Use the free `sslip.io` name for the server's IP, for example
`FS_DOMAIN=34-44-240-59.sslip.io` and `FS_PUBLIC_BASE_URL=https://34-44-240-59.sslip.io`. Caddy gets a
real certificate for it, so HTTPS and the Claude connector work. Switch to your own domain later.

To also make `https://<server IP>` open the app (browsers otherwise reject it, because the
certificate is for the name), copy `deploy/caddy/ip-redirect.caddy.example` to
`deploy/caddy/ip-redirect.caddy`, put in the IP, set `FS_DEFAULT_SNI=<the IP>` in `.env` (browsers
send no server name when opening an IP) and run `docker compose up -d --build web`. Caddy gets a
short-lived Let's Encrypt certificate for the IP and redirects to the domain.

## 4. Start

```bash
docker compose up -d --build
docker compose ps          # all services "Up"
curl https://$FS_DOMAIN/v1/health
```

The API applies database migrations, prepares the job queue and creates the Superroot account on start. The worker transcribes new recordings and voice notes every minute and closes open work days at the configured hour. Open
`https://<your domain>` and log in as `superroot` with `FS_BOOTSTRAP_PASSWORD`.

## 5. Update to a new version

```bash
git pull
docker compose up -d --build
```

## 6. Backups

Daily database dump and file archive (add to `crontab -e`):

```bash
0 2 * * * cd ~/s3fieldsurveydata && docker compose exec -T db pg_dump -U fieldsurvey -Fc fieldsurvey > ~/backups/db-$(date +\%F).dump && find ~/backups -name 'db-*' -mtime +30 -delete
30 2 * * * docker run --rm -v s3fieldsurveydata_files:/f -v ~/backups:/b alpine tar czf /b/files-$(date +\%F).tgz -C /f . && find ~/backups -name 'files-*' -mtime +30 -delete
```

Restore: `docker compose exec -T db pg_restore -U fieldsurvey -d fieldsurvey --clean < db-YYYY-MM-DD.dump`.

## 7. Connect Claude (admin roles)

See `docs/CLAUDE_CONNECTOR.md`.

## 8. Surveyor phones

Surveyors open `https://<your domain>` in Chrome (Android) or Safari (iPhone), log in, and choose
**Add to Home screen**. On iPhone, set Settings > Safari > Location to **Allow** for the site so
location is asked only once.
