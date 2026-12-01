# Deployment (Phase 14)

How to run StackNova on a municipal server. Decision record: ADR-43. Development is different: PostgreSQL in Docker plus the backend and frontend on the host (README).

## Architecture

```
 Internet ──► :443/:80 ──► web (nginx, unprivileged)  ──►  backend (FastAPI, 1 process)  ──►  db (PostgreSQL 16)
                           • HTTPS, security headers         • runs as uid 10001                • no published port
                           • rate & size limits              • code read-only                   • internal network,
                           • serves the app and /media       • connects as stacknova_app          no internet
                           network "edge" ──────────────────── (rows only)                       network "internal"
                                                             ▲
                                     migrate (one-shot): alembic upgrade head as the owner, then exits
```

| Service | Image | Network | Writes to | Restart |
|---|---|---|---|---|
| `db` | `pgvector/pgvector:pg16` | internal | volume `postgres_data` | unless-stopped |
| `migrate` | `stacknova-backend` | internal | — | no (runs once per start) |
| `backend` | `stacknova-backend` | internal + edge | volume `media_data`, `/tmp` | unless-stopped |
| `web` | `stacknova-web` | edge (fixed address) | `/tmp` only | unless-stopped |

**Startup order:** `db` must be healthy (`pg_isready`), then `migrate` must exit successfully, then `backend` must be healthy (`/api/v1/health/ready`, which checks the database), and only then does `web` start. A failed migration stops the start; the old version keeps nothing half-migrated running.

## Server requirements

- Linux with Docker Engine and the Compose plugin (v2 or later). 2 CPU cores, 4 GB RAM and 20 GB disk are ample for the pilot, plus backup space. A local AI model needs much more; see [AI.md](AI.md).
- A DNS name for the site, and ports 80 and 443 reachable from the internet. Nothing else needs to be reachable.
- A user that may run Docker. Members of the `docker` group effectively have root on the host: keep the group to the operators.

## First deployment

```bash
git clone <repository> /srv/stacknova && cd /srv/stacknova
cp .env.production.example .env.production   # then edit: PUBLIC_BASE_URL, SERVER_NAME, CORS_ORIGINS, map tiles
sh infrastructure/scripts/init-secrets.sh     # random passwords into ./secrets (never printed, never committed)
# certificate: see "HTTPS" below → certs/fullchain.pem and certs/privkey.pem
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.production ps     # all healthy, migrate "exited (0)"
docker compose -f docker-compose.prod.yml --env-file .env.production exec backend \
    python -m app.scripts.create_admin --email admin@municipality.example --name "Full Name"
```

**Required settings:**
- `PUBLIC_BASE_URL` must be the final https address, because printed QR codes contain it. Production refuses to start without a real https address.
- `SERVER_NAME` is its host name.
- `CORS_ORIGINS` is the same address.
- Map tiles: `VITE_MAP_TILE_URL`, `VITE_MAP_TILE_ATTRIBUTION`, and `MAP_TILE_ORIGIN` for the content security policy. The OpenStreetMap default is for development only ([MAPS.md](MAPS.md)).

Demo content is never shown in production, and the demo seed is not run there.

**Existing database (created before Phase 14):** the API role must be created once by hand. After that, start the stack as usual.

```bash
C="docker compose -f docker-compose.prod.yml --env-file .env.production"
$C exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v p="$(cat /run/secrets/app_db_password)"' <<'SQL'
CREATE ROLE stacknova_app LOGIN PASSWORD :'p';
SQL
$C exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v owner="$POSTGRES_USER" -f /stacknova-sql/app-grants.sql'
```

## HTTPS

nginx reads `certs/fullchain.pem` (certificate plus intermediates) and `certs/privkey.pem`. Keep `certs/` at mode 700; the key file must be readable inside the container (nginx runs as uid 101).

- **Municipal certificate:** copy the files in, then run `docker compose ... restart web`.
- **Let's Encrypt:** port 80 serves `/.well-known/acme-challenge/` from the `acme_challenges` volume. With certbot on the host, use webroot `/var/lib/docker/volumes/stacknova-prod_acme_challenges/_data`, then copy or link the issued files into `certs/` and restart `web`. Renew automatically (certbot's timer plus a deploy hook that restarts `web`).
- **TLS settings:** TLS 1.2 and 1.3 only. HTTP redirects to `PUBLIC_BASE_URL`. HSTS lasts one year, deliberately without `includeSubDomains`, because other municipal subdomains may not all serve HTTPS.
- `check-health.sh` warns 14 days before the certificate expires.

## Secrets

The files in `secrets/` are mounted as Docker secrets at `/run/secrets/<name>`. The backend reads `/run/secrets/database_url` and `/run/secrets/ai_api_key` as settings, so secrets never appear in environment variables, images, `docker inspect` output or logs.

| File | Used by | Contents |
|---|---|---|
| `postgres_password` | db | Owner password (`POSTGRES_PASSWORD_FILE`) |
| `app_db_password` | db (first start) | Password of the rows-only role `stacknova_app` |
| `migrate_database_url` | migrate | Owner connection: may change the schema |
| `database_url` | backend | `stacknova_app` connection: rows only |
| `ai_api_key` | backend | Empty = no key ([AI.md](AI.md)) |

- **Permissions:** `secrets/` is 700, so other host users can't enter it. The files are 644, because Compose mounts them with their host permissions and the containers read them as non-root users.
- **Rotation:** change the password in PostgreSQL (`ALTER ROLE ... PASSWORD`), update both the password file and the URL file, then run `up -d`.

## Network and firewall

- Only `web` publishes ports (80 → 8080, 443 → 8443 inside).
- `db` is on an `internal` network: no published port and no internet access. Checked: `getent hosts example.org` fails inside it, and port 5432 is closed from the host.
- `backend` is also on the `edge` network, so it can reach a hosted AI provider if one is configured.
- **Host firewall:** allow 22 (from the operators' addresses only), 80 and 443; deny everything else inbound.
- **Caution:** ports published by Docker bypass `ufw`/`firewalld` rules. That is why only `web` publishes any. Never add `ports:` to `db`; use `docker compose exec db psql` for database work.
- Administrative access to the database is only through `docker compose exec` on the server. Staff work only through the admin interface.

## Least privilege (summary)

- **API database role** `stacknova_app`: SELECT/INSERT/UPDATE/DELETE only. Checked: `CREATE TABLE` is denied, `DROP TABLE audit_logs` needs the owner, `TRUNCATE users` is denied. Migrations run as the owner in the one-shot `migrate` container.
- **Containers:**
  - `backend` (uid 10001) and `web` (uid 101) are non-root, with read-only root filesystems, `cap_drop: ALL` and `no-new-privileges`. The application code belongs to root inside the image.
  - `db` keeps the default capabilities, which its entrypoint needs.
- **Staff roles and four-eyes approval** are unchanged ([SECURITY.md](SECURITY.md)).

## Limits

| What | Where | Value |
|---|---|---|
| Request body | nginx | 1 MB; 30 MB under `/api/v1/admin/` (photos 12 MB, 3D 25 MB, checked again by the API) |
| Body / header time | nginx | 30 s / 15 s (uploads 120 s) |
| API requests | nginx | 20 per second per address, burst 40 |
| Staff login | nginx + API | 10 per minute per address, burst 5; plus the API's per-address and per-account limits |
| Assistant + plan descriptions | nginx + API | 12 per minute (burst 6) + the API's 6 per minute |
| Connections | nginx | 50 per address |
| AI spend | API | Daily token and cost caps ([AI.md](AI.md)) |

nginx replaces `X-Forwarded-For` with the real client address. The API trusts that header only from nginx's fixed address (172.30.10.10), so a client cannot fake its way into a fresh rate-limit bucket. Checked: 12 logins with 12 different fake addresses were stopped after 5.

## Logs and error monitoring

- All services log to stdout as JSON (the API and nginx). Docker keeps 5 × 10 MB per container.
- **Read logs:** `docker compose -f docker-compose.prod.yml --env-file .env.production logs -f backend web`.
- **What logs contain:** nginx logs the path only (no query strings, no bodies). The API never logs passwords, tokens, questions, AI prompts or answers. Every response carries `X-Request-ID`, and an error message shown to a user quotes the same id, so it can be found in the logs.
- **Error monitoring:** run `infrastructure/scripts/check-health.sh` from cron every 5 minutes. It is silent when all is well. Otherwise it prints the problems and exits 1, so cron's mail (or any monitor) alerts the operators. It checks:
  - container health;
  - that the site and API answer over HTTPS;
  - certificate expiry;
  - API errors logged in the last 5 minutes.
- No external error-tracking service is configured: it would send data off the municipal server, and that needs a decision first. Forwarding the JSON logs to the municipality's log system (journald, Loki, ELK) is a configuration change: Docker's logging driver.

## Backups and restore

| Script | What | When |
|---|---|---|
| `infrastructure/backup/backup.sh` | `pg_dump` (custom format) + media archive + `SHA256SUMS` in `backups/daily/<UTC time>/`; keeps 14 days (`KEEP_DAYS`) | Daily, by cron (`15 2 * * *`) |
| `infrastructure/backup/restore-test.sh` | Restores the newest backup into a throwaway database, prints counts (migration, places, translations, media, QR codes, staff, knowledge, audit), checks the media archive, drops the throwaway database | Monthly, and after any change to backups |
| `infrastructure/backup/restore.sh <dir>` | **Replaces** the live database and media. You must type the backup name to confirm. It stops the site, recreates the database, re-applies the API role's rights, restores the data and media, then starts the site (migrations bring an older backup up to date) | Only when needed |

- Run the scripts with `sh` from the project directory. `ENV_FILE` and `BACKUP_DIR` can be overridden.
- Copy `backups/` to a second place every day: another server, or an encrypted off-site store. A backup on the same disk does not survive that disk.
- Backups contain staff e-mail addresses and password hashes: keep them at mode 700 and encrypt any off-site copy.

**Recovery targets for the pilot:** up to 24 hours of changes can be lost (daily backup; raise the frequency if content changes often). Restoring took under a minute for the test data.

## Updates and rollback

```bash
git pull
# set STACKNOVA_VERSION in .env.production to a new tag (e.g. 2026-11-20), then:
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```

The migration runs first; if it fails, the stack doesn't start the new API. To roll back, set the previous `STACKNOVA_VERSION` and run `up -d`. Images stay tagged.

A migration that changed the schema needs `alembic downgrade` first: take a backup before every update, and test the update on a staging copy.

Python packages are installed from `backend/requirements.lock.txt` (every transitive package pinned). To regenerate it after changing `requirements.txt`:

```bash
docker run --rm -v "$PWD/backend/requirements.txt:/w/requirements.txt:ro" python:3.12-slim \
  sh -c "pip install -q -r /w/requirements.txt && pip freeze"
```

Paste the output below the header comment of `requirements.lock.txt`.

## Testing the production stack on one computer

```bash
# settings for https://localhost:8443 in staging mode (copy .env.production.example, then change):
#   PUBLIC_BASE_URL=https://localhost:8443  SERVER_NAME=localhost  HTTP_PORT=8081  HTTPS_PORT=8443
#   ENVIRONMENT=staging  CORS_ORIGINS=https://localhost:8443  STACKNOVA_ENV_FILE=.env.staging-local
ENV_FILE=.env.staging-local sh infrastructure/scripts/init-secrets.sh
sh infrastructure/scripts/self-signed-cert.sh localhost
docker compose -f docker-compose.prod.yml --env-file .env.staging-local up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.staging-local exec backend python -m app.seed.demo
```

On Windows, run the scripts in Git Bash. Browsers do not trust the self-signed certificate. Remove the test stack with `down -v`; that deletes its volumes.

## Release rehearsal and private media recovery

Backups now require the PostgreSQL dump, public media archive and private media archive, with all three in SHA256SUMS. Keep backups accessible only to operators and use encrypted off-site storage. Schedule backups during a quiet or maintenance window. The database snapshot and the filesystem archives are captured sequentially. Legacy backups without private media can be examined in an isolated recovery environment.

The backup and restore scripts use docker-compose.prod.yml by default. COMPOSE_FILE, COMPOSE_PROJECT_NAME and ENV_FILE can target an explicitly selected rehearsal stack. Inspect the resolved Compose project and volumes before running a destructive restore. A backup and full restore were rehearsed on a local stack with generated credentials, a test certificate and loopback-only ports. The database migrated at a4c19e7d2b30, HTTPS returned readiness and HSTS, the public synthetic GLB had the expected model/gltf-binary type, and both restored media probes matched their original bytes.

When VITE_MAP_TILE_URL is empty, the production bundle uses the attributed local central Gjakova vector extract for Leaflet. A wider-area provider needs approved usage terms, attribution and the configured CSP image origin. Production city mode remains gated. Before launch confirm certificate provisioning, external health monitoring, off-site retention and incident ownership.
