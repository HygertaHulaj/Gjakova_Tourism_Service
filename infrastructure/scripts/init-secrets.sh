#!/usr/bin/env sh
# Creates the secret files for docker-compose.prod.yml with random passwords (ADR-43). Run once per server:
#
#   ./infrastructure/scripts/init-secrets.sh          # uses POSTGRES_DB / POSTGRES_USER from .env.production
#
# Never overwrites an existing file. Never committed (.gitignore).
# Permissions: the secrets/ directory is closed to everyone but its owner (700). The files inside are 644 because
# Compose mounts them with their host permissions and the containers read them as non-root users (API 10001,
# PostgreSQL 999); other host users still cannot reach them through the closed directory.
# The passwords are not printed: nobody needs to know them, the containers read the files.
set -eu

PROJECT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
SECRETS="$PROJECT_DIR/secrets"
ENV_FILE="${ENV_FILE:-$PROJECT_DIR/.env.production}"

value() { # value NAME DEFAULT: reads NAME=... from the env file without executing it
    found="$(grep -E "^$1=" "$ENV_FILE" 2>/dev/null | tail -n 1 | cut -d= -f2- || true)"
    echo "${found:-$2}"
}
DB_NAME="$(value POSTGRES_DB stacknova)"
DB_OWNER="$(value POSTGRES_USER stacknova)"

random() { # 40 URL-safe characters from the kernel's random generator
    LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 40
}

write() { # write NAME CONTENT
    target="$SECRETS/$1"
    if [ -e "$target" ]; then
        echo "kept     secrets/$1 (already exists)"
        return
    fi
    (umask 022 && printf '%s' "$2" >"$target")
    echo "created  secrets/$1"
}

mkdir -p "$SECRETS"
chmod 700 "$SECRETS"

[ -e "$SECRETS/postgres_password" ] || write postgres_password "$(random)"
[ -e "$SECRETS/app_db_password" ] || write app_db_password "$(random)"
OWNER_PASSWORD="$(cat "$SECRETS/postgres_password")"
APP_PASSWORD="$(cat "$SECRETS/app_db_password")"

# The API connects as the least-privilege role; migrations connect as the owner.
write database_url "postgresql+asyncpg://stacknova_app:$APP_PASSWORD@db:5432/$DB_NAME"
write migrate_database_url "postgresql+asyncpg://$DB_OWNER:$OWNER_PASSWORD@db:5432/$DB_NAME"
# Empty = no AI key. Put the provider's key here (and only here) once the Municipality has chosen one.
write ai_api_key ""
