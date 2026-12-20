# TrustLearn MVP — One-Page Final Project Summary

**Project:** TrustLearn — Learn smarter. Trust what you learn.  
**Tracks:** PS-2 (AI Hallucination Detection & Reliability Verification) & PS-4 (Personalized Learning Recommendation System)  
**Version:** `0.7.0` | **Schema:** SQLite `v10` | **Date:** 2026-12-20  

---

### What We Built
TrustLearn is a **self-hosted, offline-first, CPU-only** educational AI platform combining factual claim verification with adaptive personalized learning—without paid APIs, external LLMs, or GPUs.

- **PS-2 Verification Engine:** Segments text into claims with exact character offsets, classifies epistemic type (`FACT`/`OPINION`/`ASSUMPTION`/`INFERENCE`), retrieves evidence from a **95-record CS knowledge corpus** (`datasets/evidence.csv`), checks negation/polarity/quantifiers/internal contradictions, validates inline URLs and citations, computes a heuristic `0–100` TrustScore, and provides flagged spans with correction suggestions. Supports text, PDF/DOCX/TXT upload (5 MB chunked limit), SSRF-guarded URL verification, and pre-delivery tutor gating.
- **PS-4 Personalization Engine:** Tracks student mastery, persisted topic goals, engagement events, learning streaks, and server-graded assessments (`36` curated MCQs across `12` topics; transactional `40% prior + 60% assessment` mastery update). Ranks learning content using weakness alignment, difficulty/format fit, prerequisite DAG order, and **PS-2 TrustScore safety penalties**, with human-readable rationales and persisted recommendation history.
- **Security & Full-Stack App:** FastAPI backend (`34` OpenAPI paths) + React/TypeScript/Vite LMS dashboard with PBKDF2-310k password hashing, HttpOnly database-backed sessions, CSRF protection, strict RBAC cross-student isolation, and rate limiting.

### Key Verified Results

| Category | Metric | Result | Status / Note |
| :--- | :--- | :--- | :--- |
| **Engineering Tests** | Backend pytest / Frontend Vitest / Build | `304 passed` / `47 passed` / Passed | Verified on current repository |
| **PS-2 Detection** | v1 (30) / v2 (32) / 72-claim challenge | `96.67%` / `100.00%` / `83.33%` (F1 `0.8148`) | Local benchmarks (`v1`/`v2` frozen); scores are heuristic |
| **PS-2 False Positives** | Supported-claim FPR (v1 / v2) | `0.00%` / `0.00%` | Verified locally |
| **PS-4 Dev Diagnostics** | P@5 / Recall@5 / NDCG@10 | `0.4286` / `0.6838` / `0.9295` | Development labels only (not held-out) |
| **Docker Deployment** | Health, persistence, restart, non-root | `Up (healthy)`, `uid=999`, `v10` | Local `127.0.0.1:8000` verified |
| **Container Footprint** | RAM (post-load) / PS-2 P95 / PS-4 P95 | `56.21 MiB` / `98.15 ms` / `50.71 ms` | Meets `<=4 GB`, `<10 s`, `<1 s` |

### Key Artifacts
- Architecture diagram: `docs/architecture_diagram.pdf`
- OpenAPI specification: `docs/openapi.json`
- Model & technique card: `docs/MODEL_AND_TECHNIQUE_CARD.md`
- Evaluation reports: `reports/ps2_evaluation.md`, `reports/p3_evaluation.md`, `reports/ps4_evaluation.md`
- Docker acceptance report: `docs/DOCKER_DEPLOYMENT_ACCEPTANCE.md`
- Demo script & shot list: `docs/DEMO_VIDEO_SCRIPT.md`
- Full acceptance report: `docs/FINAL_SUBMISSION_ACCEPTANCE.md`

### Honest Boundaries & Remaining External Inputs
1. **Official AMYPO evaluation data** (held-out PS-2/PS-4 datasets, independent relevance labels, 3-mentor panel ratings, and real `engagement_logs.csv`) is not yet provided; **no** official lift or mentor metrics are claimed.
2. **Public HTTPS/TLS deployment** requires a real domain and populated `.env` for `docker-compose.prod.yml` + `deploy/Caddyfile`; current verification is local Docker on `127.0.0.1:8000`.
3. **Demo video recording** is scripted (`docs/DEMO_VIDEO_SCRIPT.md`) and ready to record as MP4.
