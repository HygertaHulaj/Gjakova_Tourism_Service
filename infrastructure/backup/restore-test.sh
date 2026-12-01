#!/usr/bin/env sh
# Restore drill (ADR-43): proves the newest backup can be restored, WITHOUT touching the live database.
#
#   ./infrastructure/backup/restore-test.sh             # monthly, and after every change to the backup setup
#
# Restores the newest backup into a throw-away database inside the database container, prints what it contains,
# checks the media archive, and drops the throw-away database. Record the result in the operations log.
set -eu
# Git Bash on Windows would rewrite container paths such as /data; harmless elsewhere.
export MSYS_NO_PATHCONV=1

PROJECT_DIR="$(cd "$(dirname "$0")/../.." && (pwd -W 2>/dev/null || pwd))"  # pwd -W: native path on Git Bash
ENV_FILE="${ENV_FILE:-$PROJECT_DIR/.env.production}"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_DIR/backups}"
export COMPOSE_FILE="${COMPOSE_FILE:-$PROJECT_DIR/docker-compose.prod.yml}"
compose() {
    docker compose --env-file "$ENV_FILE" "$@"
}
TEST_DB="stacknova_restore_test_$$"

LATEST="$(ls -1d "$BACKUP_DIR"/daily/*/ 2>/dev/null | sort -r | head -n 1)"
if [ -z "$LATEST" ]; then
    echo "No backups in $BACKUP_DIR/daily" >&2
    exit 1
fi
echo "Testing $LATEST"
(cd "$LATEST" && sha256sum -c --quiet SHA256SUMS)
echo "checksums: OK"

cleanup() {
    compose exec -T db sh -c "dropdb -U \"\$POSTGRES_USER\" --if-exists $TEST_DB" || true
}
compose exec -T db sh -c "createdb -U \"\$POSTGRES_USER\" $TEST_DB"
trap cleanup EXIT
compose exec -T db sh -c "pg_restore -U \"\$POSTGRES_USER\" -d $TEST_DB --no-owner --no-acl --exit-on-error" \
    <"$LATEST/database.dump"
compose exec -T db sh -c "psql -U \"\$POSTGRES_USER\" -d $TEST_DB -At -v ON_ERROR_STOP=1" <<'SQL'
SELECT 'migration:          ' || version_num FROM alembic_version;
SELECT 'places:             ' || count(*) FROM places;
SELECT 'published places:   ' || count(*) FROM places WHERE status = 'published';
SELECT 'place translations: ' || count(*) FROM place_translations;
SELECT 'media records:      ' || count(*) FROM place_media;
SELECT 'QR codes:           ' || count(*) FROM qr_codes;
SELECT 'staff accounts:     ' || count(*) FROM users;
SELECT 'knowledge chunks:   ' || count(*) FROM knowledge_chunks;
SELECT 'audit entries:      ' || count(*) FROM audit_logs;
SQL

MEDIA_FILES="$(tar -tf "$LATEST/media.tar" | grep -vc '/$' || true)"
echo "media files in archive: $MEDIA_FILES"
if [ ! -f "$LATEST/private-media.tar" ]; then
    echo "Private media is missing from this backup." >&2
    exit 1
fi
PRIVATE_FILES="$(tar -tf "$LATEST/private-media.tar" | grep -vc '/$' || true)"
echo "private media files in archive: $PRIVATE_FILES"
echo "Restore test passed."
