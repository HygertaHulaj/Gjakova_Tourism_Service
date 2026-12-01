#!/usr/bin/env sh
# Daily backup of the production stack (ADR-43): database dump + uploaded media + checksums.
#
#   ./infrastructure/backup/backup.sh                 # from the project directory on the server, e.g. by cron:
#   15 2 * * *  cd /srv/stacknova && ./infrastructure/backup/backup.sh >> backups/backup.log 2>&1
#
# Settings (environment): BACKUP_DIR (default ./backups), KEEP_DAYS (default 14), ENV_FILE (default .env.production).
# Copy the backup directory to a second location (another server or an encrypted off-site store): a backup on the
# same disk does not survive the loss of that disk.
set -eu
umask 077
# Git Bash on Windows would rewrite container paths such as /data; harmless elsewhere.
export MSYS_NO_PATHCONV=1

PROJECT_DIR="$(cd "$(dirname "$0")/../.." && (pwd -W 2>/dev/null || pwd))"  # pwd -W: native path on Git Bash
ENV_FILE="${ENV_FILE:-$PROJECT_DIR/.env.production}"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_DIR/backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
export COMPOSE_FILE="${COMPOSE_FILE:-$PROJECT_DIR/docker-compose.prod.yml}"
compose() {
    docker compose --env-file "$ENV_FILE" "$@"
}

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
TARGET="$BACKUP_DIR/daily/.$STAMP.partial"
FINAL="$BACKUP_DIR/daily/$STAMP"
mkdir -p "$BACKUP_DIR/daily"
chmod 700 "$BACKUP_DIR"
if [ -e "$FINAL" ]; then
    echo "A complete backup already exists for $STAMP." >&2
    exit 1
fi
mkdir "$TARGET"

echo "[$STAMP] backing up to $FINAL"
# Custom format (compressed, restorable table by table). Ownership and grants are re-applied on restore.
compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-acl' \
    >"$TARGET/database.dump"
compose exec -T backend tar -C /data -cf - media >"$TARGET/media.tar"
compose exec -T backend tar -C /data -cf - private-media >"$TARGET/private-media.tar"
(cd "$TARGET" && sha256sum database.dump media.tar private-media.tar >SHA256SUMS)

DUMP_SIZE="$(wc -c <"$TARGET/database.dump" | tr -d ' ')"
MEDIA_FILES="$(tar -tf "$TARGET/media.tar" | grep -vc '/$' || true)"
if [ "$DUMP_SIZE" -lt 1024 ]; then
    echo "ERROR: the database dump is suspiciously small ($DUMP_SIZE bytes)" >&2
    exit 1
fi
echo "database.dump: $DUMP_SIZE bytes; media files: $MEDIA_FILES"
mv "$TARGET" "$FINAL"

# Retention: daily backups older than KEEP_DAYS are removed (only inside BACKUP_DIR/daily).
find "$BACKUP_DIR/daily" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP_DAYS" -exec rm -rf {} +
echo "done"
