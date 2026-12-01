# syntax=docker/dockerfile:1
# Backend image (ADR-43). Two stages: dependencies are installed with exact versions (requirements.lock.txt) into a
# virtual environment, which is copied into a clean runtime image. The application code belongs to root and is
# read-only for the unprivileged user that runs it; only the media volumes are writable.

FROM python:3.12-slim AS deps
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_ROOT_USER_ACTION=ignore
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt requirements.lock.txt /tmp/
RUN pip install -r /tmp/requirements.txt -c /tmp/requirements.lock.txt

# Opt-in test image; the runtime stage remains the default production target.
FROM deps AS test-deps
COPY requirements-dev.txt /tmp/
RUN pip install -r /tmp/requirements-dev.txt -c /tmp/requirements.lock.txt

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH \
    MEDIA_DIR=/data/media \
    PRIVATE_MEDIA_DIR=/data/private-media
RUN groupadd --gid 10001 stacknova \
    && useradd --uid 10001 --gid stacknova --no-create-home --shell /usr/sbin/nologin stacknova \
    && mkdir -p /data/media /data/private-media \
    && chown 10001:10001 /data/media /data/private-media \
    && chmod 0700 /data/private-media
COPY --from=deps /opt/venv /opt/venv
WORKDIR /app
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

USER 10001:10001
EXPOSE 8010
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(urllib.request.urlopen('http://127.0.0.1:8010/api/v1/health/ready', timeout=4).status != 200)"]
# One process: the login and assistant rate limiters live in memory (ADR-23/41); nginx adds an outer limit.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010", "--no-server-header", "--timeout-graceful-shutdown", "20"]
