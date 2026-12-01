#!/usr/bin/env sh
# Health and error check for cron (ADR-43). Prints problems and exits 1 so cron's e-mail (or any monitor that
# watches exit codes) alerts the operator. Silent and exit 0 when everything is fine.
#
#   */5 * * * *  cd /srv/stacknova && sh infrastructure/scripts/check-health.sh
#
# Checks: every service healthy, the public site and the API answer over HTTPS, the certificate is not about to
# expire, and the API logged no errors in the last 5 minutes.
set -u
export MSYS_NO_PATHCONV=1

PROJECT_DIR="$(cd "$(dirname "$0")/../.." && (pwd -W 2>/dev/null || pwd))"
ENV_FILE="${ENV_FILE:-$PROJECT_DIR/.env.production}"
COMPOSE="docker compose -f $PROJECT_DIR/docker-compose.prod.yml --env-file $ENV_FILE"
BASE_URL="$(grep -E '^PUBLIC_BASE_URL=' "$ENV_FILE" | tail -n 1 | cut -d= -f2-)"
CURL_OPTS="${CURL_OPTS:-}"  # e.g. -k on a test machine with a self-signed certificate
problems=""

for service in db backend web; do
    state="$($COMPOSE ps --format '{{.Health}}' "$service" 2>/dev/null)"
    [ "$state" = "healthy" ] || problems="$problems\n- service $service is '${state:-not running}'"
done
# shellcheck disable=SC2086
curl -fsS $CURL_OPTS --max-time 10 "$BASE_URL/" >/dev/null || problems="$problems\n- the site does not answer at $BASE_URL"
# shellcheck disable=SC2086
curl -fsS $CURL_OPTS --max-time 10 "$BASE_URL/api/v1/health/ready" >/dev/null || problems="$problems\n- the API is not ready"

CERT="$PROJECT_DIR/certs/fullchain.pem"
if command -v openssl >/dev/null 2>&1 && [ -f "$CERT" ]; then
    openssl x509 -checkend $((14 * 24 * 3600)) -noout -in "$CERT" >/dev/null || \
        problems="$problems\n- the TLS certificate expires within 14 days"
fi

errors="$($COMPOSE logs --since 5m --no-log-prefix backend 2>/dev/null | grep -c '"level": *"ERROR"' || true)"
[ "${errors:-0}" -eq 0 ] || problems="$problems\n- the API logged $errors error(s) in the last 5 minutes (docker compose logs backend)"

if [ -n "$problems" ]; then
    printf 'StackNova health check failed at %s:%b\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$problems"
    exit 1
fi
