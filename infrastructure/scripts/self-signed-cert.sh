#!/usr/bin/env sh
# A self-signed certificate for testing the production stack on one machine or a staging server.
# Browsers will warn: never use it for the public site (use the Municipality's certificate or Let's Encrypt,
# docs/DEPLOYMENT.md).
#
#   ./infrastructure/scripts/self-signed-cert.sh localhost
set -eu

NAME="${1:-localhost}"
PROJECT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
CERTS="$PROJECT_DIR/certs"
mkdir -p "$CERTS"
chmod 700 "$CERTS"  # the key file is 644 so nginx (uid 101) can read it; the closed directory protects it
if [ -e "$CERTS/fullchain.pem" ]; then
    echo "certs/fullchain.pem already exists; remove it first to replace it." >&2
    exit 1
fi

# OpenSSL from a throw-away container, so the host needs nothing but Docker.
MSYS_NO_PATHCONV=1 docker run --rm -v "$CERTS:/out" alpine:3.22 sh -c "
  apk add --no-cache openssl >/dev/null &&
  openssl req -x509 -newkey rsa:2048 -nodes -days 30 \
    -subj '/CN=$NAME' -addext 'subjectAltName=DNS:$NAME' \
    -keyout /out/privkey.pem -out /out/fullchain.pem 2>/dev/null &&
  chmod 644 /out/fullchain.pem && chmod 644 /out/privkey.pem"
echo "Created certs/fullchain.pem and certs/privkey.pem for $NAME (valid 30 days, self-signed)."
