# TrustLearn Docker Deployment Acceptance Report

**Date:** 2026-12-20  
**Scope:** Local container deployment and end-to-end live API acceptance verification (`docker-compose.yml`).  
**Public HTTPS Deployment:** Not performed on this local workstation (requires a real domain, DNS records, and populated `.env` for `docker-compose.prod.yml`).

---

## 1. Docker Engine & Configuration Status
- **Docker Desktop Engine:** Running (`29.10.2`, context `desktop-linux`, PID `18712`).
- **Pre-deploy SQLite Backup:** Created and integrity-checked at `/app/data/backups/trustlearn_backup_20261220_161521Z.db` inside named volume `trustlearn-mvp_trustlearn_data`.
- **Development Compose Validation:** `docker compose -f docker-compose.yml config --quiet` → exit code **`0`**.
- **Production Compose Validation:** `docker compose -f docker-compose.prod.yml config --quiet` fails closed (exit code `1`) as designed until `.env` is populated with `TRUSTLEARN_DOMAIN`, `TRUSTLEARN_CORS_ORIGINS`, and `TRUSTLEARN_ALLOWED_HOSTS`.
- **Git Secret Hygiene:** `.env` confirmed ignored by `.gitignore` (`trustlearn-mvp/.gitignore:57:.env`).

## 2. Defect Discovered & Fixed During Docker Build/Run
- **Python 3.11 Compatibility Fix:** On initial container startup (`python:3.11-slim`), `uvicorn` crashed with `NameError: name 'List' is not defined` in `backend/api/v1/verify.py:291` (hidden on local Python 3.14 due to PEP 649 deferred annotations).
- **Fix Applied:** Added `List` to `from typing import Any, Dict, List, Optional` in `backend/api/v1/verify.py`.
- **Targeted Re-validation:** `pytest tests/test_verify_v1.py tests/test_verification_revision.py -q` → **`29 passed, 1 warning in 6.03s`**.

## 3. Image Build & Container Status
- **Image Built:** `trustlearn-mvp-api:latest` (cached rebuild after fix completed cleanly).
- **Container:** `trustlearn-mvp-backend` → **`Up (healthy)`**.
- **Port Binding:** Strictly loopback `127.0.0.1:8000->8000/tcp`.
- **Runtime User:** Non-root `uid=999(trustlearn) gid=999(trustlearn)`.
- **Persistent Volume:** `trustlearn-mvp_trustlearn_data` mounted at `/app/data/trustlearn.db` (`-rw-r--r-- trustlearn trustlearn`).
- **Automatic Schema Migration:** Migrated cleanly to **`SCHEMA_VERSION: 10`** preserving all **`35`** students, **`12`** topics, **`50`** content records, and **`36`** questions.

## 4. Live Containerized API Verification (`http://127.0.0.1:8000`)
Tested using isolated synthetic student `STU_DOCKER_ACC` (cleaned up completely afterward; `LEFT_ACC: 0`, `LEFT_USERS: 0`, `TOTAL_STUDENTS: 35`).

| Endpoint | Method | Status | Observed Result |
| :--- | :--- | :--- | :--- |
| `/api/v1/health` | `GET` | `200` | `healthy`, `trustlearn-backend`, `v0.7.0` + `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy: strict-origin-when-cross-origin`, `permissions-policy: camera=(), microphone=(), geolocation=()` |
| `/api/v1/verify` (supported LIFO) | `POST` | `200` | `verdict: "trustworthy"`, `reliability_score: 99.9` |
| `/api/v1/verify` (contradicted FIFO) | `POST` | `200` | `verdict: "fabricated"`, `reliability_score: 36.5`, `flagged_spans: 1` |
| `/api/v1/students/STU_DOCKER_ACC/mastery` | `GET` | `200` | Returned `1` topic for `STU_DOCKER_ACC` |
| `/api/v1/recommend` | `POST` | `200` | Returned `5` recommendations (`top1: CNT_009`, `score: 0.985`) |
| `/api/v1/students/STU_DOCKER_ACC/goals` | `PUT` | `200` | Goal persisted (`TOPIC_001`, `target_score: 85.0`) |
| `/api/v1/students/STU_DOCKER_ACC/recommendation-history` | `GET` | `200` | `total: 1` |
| `/api/v1/students/STU_001/mastery` (as `STU_DOCKER_ACC`) | `GET` | `403` | Cross-student RBAC isolation enforced |

## 5. Restart Persistence & Log Check
- Executed `docker compose -f docker-compose.yml restart api`.
- Container returned healthy and served `200 OK` on `GET /api/v1/health`, `GET /api/v1/students/STU_DOCKER_ACC/goals`, and `GET /api/v1/students/STU_DOCKER_ACC/recommendation-history` post-restart.
- Container logs contained clean Uvicorn startup/shutdown and HTTP access lines with no secrets, passwords, or stack traces.

## 6. Measured Resource & Latency Performance
- **Container RAM (pre-load):** `57.63 MiB / 2 GiB (2.81%)` — `CPU: 0.34%`
- **Container RAM (post-load):** `56.21 MiB / 2 GiB (2.74%)` — `CPU: 0.26%` (requirement: `≤ 4 GB` — **PASS**)
- **PS-2 `/api/v1/verify` (20 calls):** mean `84.06 ms`, p95 **`98.15 ms`**, max `99.34 ms` (requirement: `< 10,000 ms` — **PASS**)
- **PS-4 `/api/v1/recommend` (25 calls):** mean `45.81 ms`, p95 **`50.71 ms`**, max `53.32 ms` (requirement: `< 1,000 ms` — **PASS**)

## 7. Local Access URLs
- **Backend API Base URL:** `http://127.0.0.1:8000`
- **Health Endpoint:** `http://127.0.0.1:8000/api/v1/health`
- **OpenAPI Docs (dev mode):** `http://127.0.0.1:8000/docs`

## 8. Remaining External Blockers
1. **Public HTTPS / TLS Deployment:** Requires a real domain, DNS records, and populated `.env` for `docker-compose.prod.yml` (`Caddy` TLS termination).
2. **External Official Evaluation Data:** Independent AMYPO PS-4 relevance labels, three-mentor human judging (20 sets), genuine `engagement_logs.csv`, and gold span annotations remain unavailable externally.
3. **Submission Deliverables:** Architecture diagram, consolidated technique/model card, demo video, and one-page summary.
