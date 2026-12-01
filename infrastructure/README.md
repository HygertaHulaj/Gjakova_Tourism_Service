# Infrastructure

Production and staging run with `docker-compose.prod.yml` in the repository root. Full guide: [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md). Development uses `docker-compose.yml` (PostgreSQL only).

| Path | Contents |
|---|---|
| `nginx/Dockerfile` | Web image: builds the frontend and serves it with unprivileged nginx |
| `nginx/templates/` | nginx configuration, filled from the environment at start: TLS, security headers, rate limits, size limits, `/api` proxy, `/media` |
| `nginx/snippets/` | Shared proxy settings |
| `postgres/init/` | First start of the database: creates the rows-only API role |
| `postgres/sql/app-grants.sql` | The API role's rights; applied at creation and again after a restore |
| `backup/backup.sh` | Daily database dump + media archive + checksums, with retention |
| `backup/restore-test.sh` | Restore drill into a throwaway database (live data untouched) |
| `backup/restore.sh` | Full restore (destructive, asks for confirmation) |
| `scripts/init-secrets.sh` | Creates the secret files with random passwords |
| `scripts/self-signed-cert.sh` | Test certificate for a local or staging run |
| `scripts/check-health.sh` | Cron health and error check (exit 1 and a message on any problem) |
