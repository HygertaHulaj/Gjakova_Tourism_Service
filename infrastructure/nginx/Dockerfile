# syntax=docker/dockerfile:1
# Web image (ADR-43): builds the Vue frontend and serves it with nginx, which also proxies /api to the backend,
# serves /media from the shared volume and terminates HTTPS. Build context: the repository root.
#
#   docker build -f infrastructure/nginx/Dockerfile --build-arg VITE_MAP_TILE_URL=... .

FROM node:22-slim AS build
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Map tiles are chosen at build time (ADR-35, docs/MAPS.md). Empty uses the bundled city extract.
ARG VITE_MAP_TILE_URL=""
ARG VITE_MAP_TILE_ATTRIBUTION=""
ARG VITE_MAP_MAX_ZOOM=""
ENV VITE_API_BASE_URL=/api \
    VITE_MAP_TILE_URL=$VITE_MAP_TILE_URL \
    VITE_MAP_TILE_ATTRIBUTION=$VITE_MAP_TILE_ATTRIBUTION \
    VITE_MAP_MAX_ZOOM=$VITE_MAP_MAX_ZOOM
RUN npm run build

# Unprivileged nginx: runs as uid 101, listens on 8080 (HTTP) and 8443 (HTTPS); compose maps them to 80/443.
FROM nginxinc/nginx-unprivileged:1.28-alpine
COPY infrastructure/nginx/snippets/ /etc/nginx/snippets/
# *.template files are filled from the environment at start (SERVER_NAME, PUBLIC_BASE_URL, MAP_TILE_ORIGIN).
COPY infrastructure/nginx/templates/ /etc/nginx/templates/
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080 8443
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
