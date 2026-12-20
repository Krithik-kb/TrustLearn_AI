# TrustLearn MVP

TrustLearn is an offline-first, CPU-only educational AI platform integrating **PS-2 (AI Hallucination Detection & Reliability Verification)** and **PS-4 (Personalized Learning Recommendations & Adaptive Learning)**.

By pairing student mastery tracking, prerequisite-aware learning paths, and server-graded assessments with claim-level factual verification and TrustScore safety penalties, TrustLearn recommends content tailored to individual knowledge gaps while flagging unsupported, misleading, or contradicted statements.

---

## Architecture

See the full vector diagram in [`docs/architecture_diagram.pdf`](docs/architecture_diagram.pdf) and exported API contract in [`docs/openapi.json`](docs/openapi.json) (`34` paths, FastAPI `v0.7.0`).

```text
React + TypeScript + Vite Frontend
              |
              v
FastAPI Backend & Security Layer (HttpOnly cookie, CSRF, PBKDF2-310k, RBAC, rate limits)
   |-- PS-4 Engine: personalization_service, curriculum_path_service, content_representation_service
   |-- PS-2 Engine: response_analyzer, clause_verifier, evidence_retriever, internal_contradiction_service, citation_validator, trustscore_service
   `-- Integration: ranking_service, integration_service, tutor_service (pre-delivery verification)
              |
              v
SQLite (Schema v10, persistent volume) + Production Evidence Corpus (datasets/evidence.csv, 95 records)
```

---

## Verified Current Metrics (2026-12-20)

Metrics are strictly separated between **development/diagnostic benchmarks** and **official held-out evaluation**.

### PS-2 — AI Hallucination Detection
| Evaluation Set | Classification | Key Result |
| :--- | :--- | :--- |
| `datasets/verification_benchmark.csv` (30 cases) | Development benchmark | **96.67%** accuracy, **0.00%** supported FPR, **1.0000** contradicted recall |
| `datasets/verification_benchmark_v2.csv` (32 cases) | Held-out local gold-span benchmark | **100.00%** accuracy, **1.0000** exact-offset+label span F1 |
| `tests/data/independent_challenge_dataset.json` (72 claims) | Independent local challenge (`scripts/eval_p3_generalisation.py`) | **83.33%** accuracy, **0.8148** macro F1, **5/5** edge-case suite |
| Containerized `/api/v1/verify` latency (20 calls) | Live Docker runtime | Mean `84.06 ms`, **P95 `98.15 ms`** (requirement: `< 10 s`) |

> **Honesty note:** `hallucination_probability` and `reliability_score` are deterministic heuristic scores, **not** statistically calibrated neural probabilities.

### PS-4 — Personalized Recommendations & Adaptation
| Metric | Value | Classification |
| :--- | :--- | :--- |
| Macro Precision@5 / Recall@5 / NDCG@10 | **0.4286 / 0.6838 / 0.9295** | Development diagnostics (weakness-derived labels) |
| Containerized `/api/v1/recommend` latency (25 calls) | Mean `45.81 ms`, **P95 `50.71 ms`** | Live Docker runtime (requirement: `< 1 s`) |
| Container RAM (pre-load / post-load) | **57.63 MiB / 56.21 MiB** | Live Docker runtime (requirement: `<= 4 GB`) |
| Official AMYPO held-out labels & engagement replay | **PENDING_OFFICIAL_DATA** | No official `engagement_logs.csv` or mentor ratings fabricated |

### Automated Tests & Build
- **Backend pytest suite:** `304 passed`
- **Frontend Vitest suite:** `47 passed` (`9` test files)
- **Frontend TypeScript + Vite build:** Passed (`tsc -b && vite build`)

---

## Key Official & Platform Endpoints

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `POST` | `/api/v1/verify` | Claim-level verification, spans, citations, TrustScore & verdict |
| `POST` | `/api/v1/verify/document` | PDF/DOCX/TXT upload verification (5 MB chunked limit) |
| `POST` | `/api/v1/verify/url` | SSRF-guarded external URL verification |
| `POST` | `/api/v1/verify/pre-delivery` | Pre-delivery gate for AI tutor responses |
| `POST` | `/api/v1/recommend` | Top-k personalized, TrustScore-ranked recommendations |
| `GET` | `/api/v1/students/{student_id}/mastery` | Student mastery profile and weakness breakdown |
| `PUT/GET` | `/api/v1/students/{student_id}/goals` | Persisted student topic goals |
| `GET` | `/api/v1/students/{student_id}/recommendation-history` | Persisted recommendation history |
| `GET/POST` | `/api/v1/students/{student_id}/assessments` | Server-graded assessments updating SQLite mastery |
| `POST` | `/api/v1/auth/login`, `/logout`, `GET /me` | Cookie session + CSRF authentication |
| `GET` | `/api/v1/health` | Service health status |

Full schema: [`docs/openapi.json`](docs/openapi.json).

---

## Local Setup & Quickstart

### Prerequisites
- Python 3.11+ (Docker image uses `python:3.11-slim`)
- Node.js 18+ (for frontend development/build)
- Docker Desktop / Docker Engine (for containerized execution)

### 1. Backend (Local Python)
```bash
cd trustlearn-mvp
python -m venv venv
.\venv\Scripts\activate      # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

### 2. Frontend (Local Vite)
```bash
cd trustlearn-mvp/frontend
npm install
npm run dev
```

### 3. Tests & Reproducible Evaluations
```bash
# Backend & frontend tests
pytest -v
cd frontend && npm test -- --run && npm run build

# Reproducible evaluation harnesses (do not overwrite benchmarks)
python scripts/eval_ps2.py
python scripts/eval_ps4.py
python scripts/eval_p3_generalisation.py          # read-only stdout check
```

### 4. Local Docker Deployment (Verified)
```bash
cd trustlearn-mvp
docker compose up -d --build
curl http://127.0.0.1:8000/api/v1/health
```
- Container binds strictly to **`127.0.0.1:8000`** as non-root `uid=999(trustlearn)`.
- SQLite data persists in named volume `trustlearn-mvp_trustlearn_data` (schema `v10`).
- Local API docs: `http://127.0.0.1:8000/docs`.

### 5. Production Compose (Fail-Closed HTTPS Template)
`docker-compose.prod.yml` + `deploy/Caddyfile` require a real domain and populated `.env` (copied from `.env.production.example`). Public HTTPS/TLS deployment has **not** been executed in this local environment. See [`docs/PRODUCTION_DEPLOYMENT.md`](docs/PRODUCTION_DEPLOYMENT.md).

---

## Submission Package Index

- **Architecture Diagram:** [`docs/architecture_diagram.pdf`](docs/architecture_diagram.pdf)
- **OpenAPI Specification:** [`docs/openapi.json`](docs/openapi.json)
- **Model & Technique Card:** [`docs/MODEL_AND_TECHNIQUE_CARD.md`](docs/MODEL_AND_TECHNIQUE_CARD.md)
- **PS-2 Evaluation Report:** [`reports/ps2_evaluation.md`](reports/ps2_evaluation.md) | P3 Check: [`reports/p3_evaluation.md`](reports/p3_evaluation.md)
- **PS-4 Evaluation Report:** [`reports/ps4_evaluation.md`](reports/ps4_evaluation.md) | Ranking: [`reports/ranking_evaluation.md`](reports/ranking_evaluation.md)
- **Docker Acceptance Report:** [`docs/DOCKER_DEPLOYMENT_ACCEPTANCE.md`](docs/DOCKER_DEPLOYMENT_ACCEPTANCE.md)
- **Demo Video Script & Shot List:** [`docs/DEMO_VIDEO_SCRIPT.md`](docs/DEMO_VIDEO_SCRIPT.md)
- **One-Page Final Summary:** [`docs/ONE_PAGE_SUMMARY.md`](docs/ONE_PAGE_SUMMARY.md)
- **Requirements Traceability:** [`docs/TRUSTLEARN_REQUIREMENTS_TRACEABILITY.md`](docs/TRUSTLEARN_REQUIREMENTS_TRACEABILITY.md)
- **Final Acceptance Report:** [`docs/FINAL_SUBMISSION_ACCEPTANCE.md`](docs/FINAL_SUBMISSION_ACCEPTANCE.md)
