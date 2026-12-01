# Docker development and testing

The full local stack uses the existing PostgreSQL 16 image, backend runtime image, Vite image and Alembic chain. Production and staging use their existing deployment configuration. [Deployment reference](DEPLOYMENT.md)

## Set up on Windows

1. Start Docker Desktop in Linux container mode and open this repository in PowerShell. The Compose overrides use !reset and !override merge tags. Update Docker Desktop if Compose reports either tag as unknown.
2. Keep the existing root .env. For a new checkout, copy .env.example to .env and set a local PostgreSQL password before first starting the stack. Keep the original database name, user and password for an existing volume. Changing POSTGRES_PASSWORD in .env cannot change the password inside an initialized PostgreSQL directory. Use single quotes around a new dotenv value that contains a literal dollar sign.
3. Run .\scripts\dev.ps1 up. Open [http://localhost:5180](http://localhost:5180). Use that hostname consistently so owner verification links and development origins work.

The Compose launcher builds the internal PostgreSQL URL from the local credentials and percent-encodes them. It uses hostname db inside Docker. Host-run backend/.env and frontend/.env are unnecessary for Compose. The development backend uses local HTTP cookie settings and disables the optional external AI provider. Use the production configuration for a deployable stack.

| Service | Purpose | Browser or host access |
|---|---|---|
| db | PostgreSQL 16 with the existing stacknova_stacknova_postgres_data volume | Internal network only |
| migrate | Reports the current revision, upgrades to head, checks the resulting head, then exits | None |
| backend | FastAPI on container port 8010 with Python polling reload | Through the Vite proxy |
| frontend | Vite with polling and browser HMR | http://localhost:5180 on host loopback |

The frontend health check tests the local page and proxied FastAPI readiness. FastAPI starts after the migration succeeds and Vite starts after FastAPI becomes healthy. The development API documentation is available at [http://localhost:5180/api/docs](http://localhost:5180/api/docs).

## Everyday commands

Run these from PowerShell. Use Ctrl+C to stop following logs.

```powershell
.\scripts\dev.ps1 up
.\scripts\dev.ps1 status
.\scripts\dev.ps1 logs -Service backend
.\scripts\dev.ps1 shell
.\scripts\dev.ps1 restart -Service frontend
.\scripts\dev.ps1 stop
```

These two commands are the raw Compose equivalent for startup and stopping.

```powershell
docker compose -p stacknova -f docker-compose.yml -f docker-compose.dev.yml up -d --build --wait
docker compose -p stacknova -f docker-compose.yml -f docker-compose.dev.yml stop
```

Use the full Compose file list consistently. The base file by itself starts only PostgreSQL on the historical loopback port 5435. The full development stack removes that host binding. Switching between the configurations can recreate the container while reattaching the same volume.

### Reloading and storage

Source folders and project configuration are bind-mounted. Vite watches Vue and TypeScript changes, and Uvicorn restarts its worker on Python changes. Both use polling so edits cross the Windows Docker Desktop filesystem bridge. The host node_modules and Python virtual environment are outside the mounts. Run up again to rebuild after changing a dependency lockfile or Dockerfile.

- backend/media is the development public media directory. Existing host-run public uploads remain available through Vite at /media.
- backend/private_media is the separate private directory. It is mounted only by the backend. The local development outbox is under backend/private_media/owner-outbox. Open the appropriate .eml locally and follow its link from the browser. Treat the message and verification fragment as credentials.
- PostgreSQL data stays in its named volume. The bind-mounted media files survive container restart. Keep these directories distinct and preserve their backups.

For manual business testing, register and verify the owner through [the local owner portal](http://localhost:5180/en/business). Use an active translated category and an existing approver account in the development database. Submit the draft with a location and a rights-cleared photo, then review it in the staff workspace. The automated browser test provides its own synthetic category and reviewer.

### Optional Gmail delivery on the local stack

1. In the root `.env`, add `SMTP_USER=your-address@gmail.com`. For Gmail, the overlay defaults to `smtp.gmail.com` and port `587`, with mandatory STARTTLS and certificate verification. The sender defaults to the SMTP account. Use `SMTP_FROM` only for that address or an authorized alias.
2. Save the Google App Password by itself in `secrets/smtp_pass` as plain UTF-8 text. This file is ignored by Git and mounted only on the opted-in backend. Keep the password out of the Compose environment and source files.
3. Run `.\scripts\dev.ps1 up -Smtp`. Use [Send verification link](http://localhost:5180/en/business/verify-email) for an existing registration. Open the email link on the computer running the stack, where `localhost:5180` resolves to StackNova.

The regular `up` command uses the private test outbox. Automated checks use the outbox, and the production onboarding gate continues to apply.

## Migrations

```powershell
.\scripts\dev.ps1 alembic-check
.\scripts\dev.ps1 migrate
```

The first command reports the current database revision, requires the repository head and checks for schema drift. The migration helper stops FastAPI during the upgrade, runs the migration job, and starts FastAPI and Vite when the job succeeds. If it fails, inspect the migration output and correct the problem before starting FastAPI.

Before applying a new revision to an existing database, take a backup and verify it separately. Retain the existing root .env and volume. Startup logs report the revision before and after upgrading. Review those revisions and check the health status before using the app. Use stop for normal shutdown. Avoid volume removal, automatic downgrades, and the production restore tooling for these development commands.

## Automated tests

```powershell
.\scripts\dev.ps1 backend-test
.\scripts\dev.ps1 backend-test -TestFile tests/test_public_businesses.py
.\scripts\dev.ps1 frontend-test
.\scripts\dev.ps1 lint
.\scripts\dev.ps1 typecheck
.\scripts\dev.ps1 build
.\scripts\dev.ps1 alembic-check
```

Pytest runs in a dedicated backend-tests image against a separate PostgreSQL container under stacknova-rehearsal. It receives a fresh database name for each invocation, and its files are local to the one-off test container. The PostgreSQL container's data is disposable and kept in a temporary filesystem. Tests can run while development is up. Frontend checks run in the existing Vite container and use fixture or mock data.

### Real Playwright check

Install the pinned host dependencies with Node 22 or newer. Edge is the default browser. Set STACKNOVA_BROWSER_CHANNEL to chrome if testing with installed Chrome.

```powershell
npm.cmd ci --prefix tests/browser
.\scripts\dev.ps1 browser-test
.\scripts\dev.ps1 stop-checks
```

The helper starts the disposable Compose application at [http://localhost:5183](http://localhost:5183), seeds synthetic records, and runs host Playwright through the real Vite proxy. It checks the homepage and language switch, Leaflet markers, owner verification and login, photo upload and submission, staff review and approval, public discovery, and photo persistence after restarting the test backend. External tile requests are blocked for reproducibility. The script captures the synthetic verification fragment internally and does not print it.

Check-stack media are isolated in tmp/stacknova-rehearsal. The live demo at 5182 and development at 5180 are outside the rehearsal project. The check project's database is temporary and is discarded when its PostgreSQL container stops. Do not use the test override with the development project name.

## Troubleshooting

- If the expected browser page is unavailable, run status. Check the migration logs, then backend and frontend logs. Ports 5180 and 5183 must be free on the host for their respective stacks. API calls from the browser go through localhost and Vite, while Vite connects to backend by Docker service name.
- If Docker reports file-sharing errors, move the workspace to a folder shared with Docker Desktop, or adjust file sharing in Docker Desktop. Keep source mounts and Python/Vite polling enabled. On Windows, deep recursive scans are slower across bind mounts.
- If the backend cannot write media, check that the two host directories are writable by the Linux container user. Keep private media outside the public mount.
- If verification returns an origin error, open the portal at the exact localhost URL advertised by that stack. Use the link from the matching outbox. A previous link can expire or be superseded by a resend.
- If the migration cannot connect to PostgreSQL, verify the existing local credentials and the mounted volume. Recover or restore access using the approved database procedure. Preserving the initialized volume takes precedence over a fresh initialization.
