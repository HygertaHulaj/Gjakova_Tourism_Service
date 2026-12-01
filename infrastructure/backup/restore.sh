#!/usr/bin/env sh
# Restore the live system from a backup (ADR-43). DESTRUCTIVE: replaces the current database and media files.
#
#   ./infrastructure/backup/restore.sh backups/daily/20261115T021500Z
#
# Asks you to type the backup name to confirm (or set RESTORE_CONFIRM to that name for automation).
# Take a fresh backup first if the current data might still be needed. Run restore-test.sh on the backup before.
set -eu
# Git Bash on Windows would rewrite container paths such as /data; harmless elsewhere.
export MSYS_NO_PATHCONV=1

PROJECT_DIR="$(cd "$(dirname "$0")/../.." && (pwd -W 2>/dev/null || pwd))"  # pwd -W: native path on Git Bash
ENV_FILE="${ENV_FILE:-$PROJECT_DIR/.env.production}"
export COMPOSE_FILE="${COMPOSE_FILE:-$PROJECT_DIR/docker-compose.prod.yml}"
compose() {
    docker compose --env-file "$ENV_FILE" "$@"
}
SOURCE="${1:?usage: restore.sh <backup directory>}"
SOURCE="$(cd "$SOURCE" && pwd)"
NAME="$(basename "$SOURCE")"

(cd "$SOURCE" && sha256sum -c --quiet SHA256SUMS)
echo "Backup $NAME: checksums OK."
if [ ! -f "$SOURCE/private-media.tar" ]; then
    echo "This backup predates private-media capture. Restore it in isolation to assess missing private assets." >&2
    exit 1
fi
echo "This REPLACES the live database and all uploaded media with backup $NAME."
if [ "${RESTORE_CONFIRM:-}" != "$NAME" ]; then
    printf 'Type the backup name to continue: '
    read -r answer
    [ "$answer" = "$NAME" ] || { echo "Cancelled."; exit 1; }
fi

echo "Stopping the site..."
compose stop web backend

echo "Recreating the database..."
compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" --force "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"'
# Rows-only rights for the API role live in the database: apply them again before the tables come back.
compose exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -v owner="$POSTGRES_USER" -f /stacknova-sql/app-grants.sql'
compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --no-acl --exit-on-error' \
    <"$SOURCE/database.dump"

echo "Restoring media..."
compose run --rm --no-deps -T backend sh -c 'find /data/media -mindepth 1 -delete && tar -C /data -xf -' \
    <"$SOURCE/media.tar"
compose run --rm --no-deps -T backend sh -c 'find /data/private-media -mindepth 1 -delete && tar -C /data -xf -' \
    <"$SOURCE/private-media.tar"

echo "Starting the site (migrations run first, bringing an older backup up to date)..."
compose up -d
echo "Restore of $NAME finished. Check the site and the admin, then record the restore in the operations log."
