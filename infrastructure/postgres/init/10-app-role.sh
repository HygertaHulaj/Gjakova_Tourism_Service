#!/bin/sh
# Least-privilege database role for the API (ADR-43). Runs once, when the database volume is first created.
#
# * POSTGRES_USER (the owner) runs the migrations: it creates and alters tables.
# * stacknova_app (the API) may only read and change rows: no CREATE, ALTER, DROP or TRUNCATE.
#
# For a database created before this script existed, see docs/DEPLOYMENT.md ("Existing database").
set -eu

APP_PASSWORD="$(cat /run/secrets/app_db_password)"
if [ -z "$APP_PASSWORD" ]; then
    echo "app_db_password secret is empty" >&2
    exit 1
fi

# psql variables (:'app_password') are only substituted in scripts read from input, not in -c commands.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v app_password="$APP_PASSWORD" <<'SQL'
CREATE ROLE stacknova_app LOGIN PASSWORD :'app_password';
SQL
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v owner="$POSTGRES_USER" \
     -f /stacknova-sql/app-grants.sql
echo "Created role stacknova_app (rows only)."
