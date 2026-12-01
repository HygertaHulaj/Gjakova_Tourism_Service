#!/usr/bin/env sh
# Package everything needed to host StackNova on a server, with the data exactly as it is on this computer:
# the code, the database (places, tours, events, staff and owner accounts, demo data, QR codes, audit log) and all
# uploaded photos, documents and 3D models.
#
#   sh scripts/export-for-hosting.sh            # from the project folder, in Git Bash, with the dev stack running
#
# Result: hosting/stacknova-hosting-<UTC time>.tar.gz
#   - the project source (everything git would keep, without node_modules, tmp, secrets, certificates or .env files)
#   - data/<UTC time>/ in the backup layout that infrastructure/backup/restore.sh reads
#     (database.dump, media.tar, private-media.tar, SHA256SUMS)
# The archive contains staff e-mail addresses, password hashes and owner details: share it only with the person who
# runs the server, and delete copies you no longer need. Follow docs/HOSTING.md on the server.
set -eu
umask 077
export MSYS_NO_PATHCONV=1

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"
DB_CONTAINER="${DB_CONTAINER:-stacknova_db}"
API_CONTAINER="${API_CONTAINER:-stacknova-backend-1}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
WORK="hosting/.work-$STAMP"
DATA="$WORK/data/$STAMP"
ARCHIVE="hosting/stacknova-hosting-$STAMP.tar.gz"

for container in "$DB_CONTAINER" "$API_CONTAINER"; do
    if [ "$(docker inspect -f '{{.State.Running}}' "$container" 2>/dev/null)" != "true" ]; then
        echo "Container $container is not running. Start the development stack first." >&2
        exit 1
    fi
done

mkdir -p "$DATA"
echo "Exporting the database..."
docker exec "$DB_CONTAINER" sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner --no-acl' \
    >"$DATA/database.dump"
echo "Exporting photos, documents and models..."
docker exec "$API_CONTAINER" tar -C /data -cf - media >"$DATA/media.tar"
docker exec "$API_CONTAINER" tar -C /data -cf - private-media >"$DATA/private-media.tar"
(cd "$DATA" && sha256sum database.dump media.tar private-media.tar >SHA256SUMS)

DUMP_SIZE="$(wc -c <"$DATA/database.dump" | tr -d ' ')"
if [ "$DUMP_SIZE" -lt 1024 ]; then
    echo "ERROR: the database dump is suspiciously small ($DUMP_SIZE bytes)" >&2
    exit 1
fi
echo "  database.dump $DUMP_SIZE bytes, $(tar -tf "$DATA/media.tar" | grep -vc '/$' || true) public files," \
    "$(tar -tf "$DATA/private-media.tar" | grep -vc '/$' || true) private files"

echo "Packaging the source..."
git ls-files --cached --others --exclude-standard | while IFS= read -r file; do
    if [ -f "$file" ]; then printf '%s\n' "$file"; fi
done >"$WORK/files.list"
tar -T "$WORK/files.list" -cf "$WORK/source.tar"
tar -C "$WORK" -rf "$WORK/source.tar" data
gzip -c "$WORK/source.tar" >"$ARCHIVE"
rm -rf "$WORK"
echo "Done: $ARCHIVE ($(du -h "$ARCHIVE" | cut -f1))"
echo "Data folder inside the archive: data/$STAMP"
