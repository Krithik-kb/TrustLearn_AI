# TrustLearn Production Deployment Guide

## 1. Required Environment Variables

Production startup is fail-closed. Set `TRUSTLEARN_PRODUCTION=true`, a real `TRUSTLEARN_DOMAIN`, explicit HTTPS `TRUSTLEARN_CORS_ORIGINS`, `TRUSTLEARN_ALLOWED_HOSTS`, `TRUSTLEARN_COOKIE_SECURE=true`, and a high-entropy service token only if external integration is enabled. Wildcard CORS, HTTP production origins, placeholder domains, and placeholder service secrets cause startup failure.

Copy `.env.production.example` to `.env` and set real domain and secret values before starting production services (never commit `.env` or use localhost defaults in production):

- `TRUSTLEARN_DOMAIN=your-trustlearn-domain.example`
- `TRUSTLEARN_DB_PATH=/app/data/trustlearn.db` (persisted on named volume `trustlearn_data`)
- `TRUSTLEARN_COOKIE_SECURE=true` (requires HTTPS termination via Caddy)
- `TRUSTLEARN_CORS_ORIGINS=https://your-trustlearn-domain.example`
- `TRUSTLEARN_ALLOWED_HOSTS=your-trustlearn-domain.example`
- `TRUSTLEARN_TRUST_PROXY_HEADERS=true`
- `TRUSTLEARN_TRUSTED_PROXY_IPS=` (optional comma-separated proxy IPs/CIDRs; defaults to loopback + private Docker/RFC1918 networks)
- `TRUSTLEARN_ENABLE_DOCS=false` (disables `/docs`, `/redoc`, and `/openapi.json` in production)
- `TRUSTLEARN_LOGIN_RATE_LIMIT=10` (per `(client_ip, username)` per 60 seconds)
- `TRUSTLEARN_VERIFY_RATE_LIMIT=60` (per `client_ip` per 60 seconds for `/api/v1/verify`, `/verify`, `/trustscore`)
- `TRUSTLEARN_DOCUMENT_VERIFY_RATE_LIMIT=20` (per `client_ip` per 60 seconds for `/api/v1/verify/document`)
- `TRUSTLEARN_URL_VERIFY_RATE_LIMIT=20` (per `client_ip` per 60 seconds for `/api/v1/verify/url`)
- `TRUSTLEARN_SERVICE_TOKEN=<high-entropy-secret>` (required only if external LMS/chatbot pre-delivery integration is enabled)
- `TRUSTLEARN_SESSION_TTL_MINUTES=480` (optional; default 8 hours)

## 2. Frontend Production Bundle (HTTPS Origin)

Build the static React bundle with the public HTTPS origin (same origin served by Caddy; never place secrets in `VITE_*` variables):

```bash
cd frontend
VITE_API_BASE_URL=https://your-trustlearn-domain.example npm run build
```

Caddy serves `frontend/dist` from `/srv/frontend` and reverse-proxies `/api/*`, `/rank`, `/personalize/*`, `/verify`, `/trustscore`, `/integrate/*`, and `/health` to `api:8000` over the private `trustlearn_internal` Docker network.

## 3. Production Architecture & Docker Compose (`docker-compose.prod.yml`)

- **Why Caddy:** Caddy provides automatic HTTPS (ACME/Let's Encrypt) with automatic HTTP→HTTPS redirection, security headers, and minimal configuration (`deploy/Caddyfile`), avoiding manual Certbot renewal scripts and Nginx TLS boilerplate.
- **Private Backend Networking:** In `docker-compose.prod.yml`, `api` exposes port `8000` only on the private `trustlearn_internal` Docker network (no host `ports:` binding). In local `docker-compose.yml`, `api` binds only `127.0.0.1:8000:8000`.
- **SQLite Single-Writer Safety:** Keep `--workers 1` when using SQLite to avoid multi-process write-lock contention and preserve in-memory rate limiting.
- **Container User & Permissions:** `Dockerfile` runs as non-root user `trustlearn` (`uid=999`) with `/app/data` owned by `trustlearn:trustlearn`.

### Production Startup & Smoke-Test Commands (on a Docker-enabled host with DNS pointing to the server)

```bash
# 1. Build and start production stack (Caddy + private API)
docker compose -f docker-compose.prod.yml up -d --build

# 2. Verify health checks & non-root user
docker compose -f docker-compose.prod.yml ps
docker exec trustlearn-mvp-backend-prod id
curl -fsS https://your-trustlearn-domain.example/api/v1/health

# 3. Verify OpenAPI docs are disabled in production (expect 404)
curl -i https://your-trustlearn-domain.example/docs

# 4. Verify SQLite persistence across container replacement (NEVER pass -v)
docker compose -f docker-compose.prod.yml down
docker compose -f docker-compose.prod.yml up -d
```

## 4. SQLite WAL Backup, Restore & Rollback

### Online Backup
Run an online backup (uses `sqlite3.Connection.backup()` + `PRAGMA integrity_check;`):

```bash
docker exec trustlearn-mvp-backend-prod python /app/scripts/backup_db.py --db /app/data/trustlearn.db --out-dir /app/data/backups
```

Copy backups off the Docker volume to host/off-site storage regularly (`docker cp trustlearn-mvp-backend-prod:/app/data/backups/<file>.db ./backups/`).

### WAL-Safe Restore
Because TrustLearn runs SQLite in `WAL` mode (`PRAGMA journal_mode = WAL;`), **always stop the backend container and remove stale `trustlearn.db-wal` and `trustlearn.db-shm` sidecar files before restoring**; otherwise SQLite may replay old WAL frames over the restored database.

Use `scripts/restore_db.py` (which verifies `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, deletes stale `-wal`/`-shm` files, copies the backup, and re-verifies):

Before replacement, the restore utility creates a timestamped `.pre_restore_*.db` rollback copy of an existing target database. Backups use microsecond timestamps and never silently overwrite a prior backup file. External/off-site copies and encrypted backup storage remain operator responsibilities.

```bash
# 1. Stop API container (leave volume intact)
docker compose -f docker-compose.prod.yml stop api

# 2. Run WAL-safe restore inside a temporary one-off container mounted to trustlearn_data
docker compose -f docker-compose.prod.yml run --rm --no-deps api \
  python /app/scripts/restore_db.py --backup /app/data/backups/<backup_file>.db --db /app/data/trustlearn.db

# 3. Start API container and verify health
docker compose -f docker-compose.prod.yml start api
curl -fsS https://your-trustlearn-domain.example/api/v1/health
```

### Rollback Procedure
1. Create a pre-deploy backup before upgrading (`backup_db.py`).
2. If an upgrade fails, stop `api`, check out the previous release tag, restore the pre-deploy backup via `restore_db.py`, and run `docker compose -f docker-compose.prod.yml up -d --build`. Never run `docker compose down -v`.

## 5. Account Provisioning

Provision admin and student accounts explicitly using `scripts/provision_users.py` rather than creating default passwords.
