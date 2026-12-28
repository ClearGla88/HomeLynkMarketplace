# HomeLynk as one web service: FastAPI answers /api and serves the built React app
# for every other path, from the same origin, so the SameSite=Lax session cookie
# always reaches the API.
#
#   docker build -t homelynk .
#   docker run -p 8000:8000 -e HOMELYNK_DATABASE_URL=postgresql://... -e HOMELYNK_SECRET_KEY=... homelynk
#
# render.yaml builds this file on Render; docker-compose.yml runs it locally with Postgres.

# ---- 1. Build the frontend ----
FROM node:22-bookworm-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
# Demo-account buttons stay hidden unless you build with --build-arg VITE_SHOW_DEMO=true.
# VITE_API_URL is left unset on purpose: the pages call the API on their own origin.
# VITE_BASE_PATH must stay unset too (no ARG for it): this image serves the app at "/",
# and the backend serves /assets/ from there. Only the GitHub Pages build uses a sub-path.
ARG VITE_SHOW_DEMO=false
RUN npm run build

# ---- 2. Python app ----
FROM python:3.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore \
    HOMELYNK_FRONTEND_DIST=/app/frontend/dist \
    HOMELYNK_UPLOAD_DIR=/app/data/uploads

# The app runs as an unprivileged user that can write only to /app/data.
RUN groupadd --gid 10001 homelynk \
    && useradd --uid 10001 --gid homelynk --no-create-home --home-dir /nonexistent \
        --shell /usr/sbin/nologin homelynk

WORKDIR /app/backend
# The exact versions CI tested. requirements.txt only sets ranges, so installing it
# here would pick up whatever was newest on the day of each deploy.
COPY backend/requirements.lock.txt ./
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist
RUN mkdir -p /app/data/uploads && chown -R homelynk:homelynk /app/data

USER homelynk
EXPOSE 8000

# Used by docker and docker compose (Render runs its own check against /api/health).
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '8000'), timeout=4)"]

# Render sets PORT; elsewhere it's 8000. uvicorn reads FORWARDED_ALLOW_IPS from the environment.
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port \"${PORT:-8000}\" --proxy-headers"]
