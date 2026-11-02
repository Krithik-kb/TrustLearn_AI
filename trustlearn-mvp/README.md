# TrustLearn MVP

TrustLearn is a trust-aware personalized learning recommendation and hallucination verification system that integrates **PS-4 (AI-Powered Personalized Content Suggestion Engine)** and **PS-2 (AI Hallucination Detection & Reliability Scoring System)**.

By pairing student mastery tracking with factual claim verification, TrustLearn ensures that recommended learning materials are customized to individual student knowledge gaps and verified for factual accuracy.

---

## Architecture & Integration (PS-2 + PS-4)

```text
Student Profile & Topic Mastery
              │
              ▼
   Personalization Engine (PS-4)
 (Topic Weakness, Difficulty, Prerequisites, Format, Time Fit)
              │
              ▼
   Candidate Learning Content
              │
              ▼
    AI Content Verification & Reliability (PS-2)
 (Claim Extraction, Ground-Truth Evidence Retrieval, Contradiction Detection)
              │
              ▼
         TrustScore Engine
              │
              ▼
  Unified Ranking & Safety Filtering Engine
  (Pedagogical Score × TrustScore with Contradiction Penalty)
              │
              ▼
 Personalized & Verified Learning Path + Transparent Explainability
```

---

## Core Implemented Modules

1. **Student Profiling & Mastery Tracking:** Models student knowledge levels, topic weaknesses (<60%), developing topics (60–79.9%), and mastered skills (≥80%) across curriculum prerequisite graphs.
2. **Personalization Engine (PS-4):** Computes multi-factor pedagogical fit scores across topic weakness alignment, difficulty progression, prerequisite resolution, format preference, and duration.
3. **AI Content Verification Engine (PS-2):** Segments arbitrary response text into discrete claim units, performs lexical and entity-based evidence retrieval against ground-truth references (`evidence.csv`), detects contradictions/negations, and flags unreliable spans with character offsets.
4. **TrustScore Engine:** Computes bounded numerical reliability scores (0–100) with heavy penalties for contradicted claims.
5. **Unified Ranking Engine:** Deterministically combines personalization fit with factual TrustScores to rank educational resources.
6. **Transparent Explainability:** Produces grounded human-readable rationales and actionable correction recommendations.
7. **Official AMYPO API v1:** RESTful FastAPI endpoints conforming to official AMYPO specifications.
8. **Interactive React Frontend:** Visual dashboard for inspecting personalized recommendations, trust breakdowns, and claim-level verification spans.

---

## Official AMYPO API v1 Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/recommend` | Recommends top-k personalized, verified learning resources for a student |
| `GET` | `/api/v1/students/{student_id}/mastery` | Returns detailed student mastery breakdown and weakness topics |
| `POST` | `/api/v1/verify` | Detects hallucinations, extracts claim spans, checks evidence, and computes TrustScore |
| `GET` | `/api/v1/health` | Official system health and service status |

*Legacy / development endpoints (`/health`, `/recommendations/{id}`, `/verify`, `/trustscore`, `/integrate`, `/rank`) remain supported for backward compatibility.*

---

## Evaluation Classification & Results

All evaluation metrics are categorized into three tiers to maintain academic integrity:

### 1. Development / Diagnostic Results (Current Repository Data)
*Evaluated on local synthetic student profiles and curated 30-case benchmark dataset.*

* **PS-2 Detection Accuracy**: **86.67%** (26 / 30 cases)
* **PS-2 False Flag Rate on Supported Claims**: **0.00%** (0 / 12 cases)
* **PS-2 p95 Latency**: **8.84 ms** (*Local CPU host measurement; requirement: < 10.0 s*)
* **PS-4 Macro NDCG@10**: **0.9295** (*Development diagnostic on synthetic weakness relevance*)
* **PS-4 Macro Recall@5**: **0.6838**
* **PS-4 Macro Precision@5**: **0.4286**
* **PS-4 p95 Latency**: **23.46 ms** (*Local CPU host measurement; requirement: < 1.0 s*)
* **Process Memory (RSS)**: **29.31 MB** (*Local CPU host measurement; requirement: ≤ 4.0 GB*)

### 2. Official AMYPO Held-Out Evaluation
* **Status**: **Pending AMYPO Judging Data**. Final official scoring will occur during live judging against hidden AMYPO evaluation datasets.

### 3. Pending Evaluations
* **Gold Span Precision/Recall**: Pending official gold character span annotations.
* **Empirical Engagement Lift**: The offline replay simulation framework (`scripts/eval_ps4.py`) is implemented and supports TrustLearn, Popularity, and Random policies with completion proxy, but strictly marks results as `PENDING_OFFICIAL_DATA` until official `engagement_logs.csv` is provided.

---

## Docker & Containerization Status

* **Static Readiness**: [Dockerfile](Dockerfile) and [docker-compose.yml](docker-compose.yml) are fully configured, audited, and statically verified for one-command startup (`docker compose up --build`).
* **Resource Ceiling**: A 2 GB memory ceiling is declared in `docker-compose.yml` (satisfying the PS-4 ≤ 4 GB limit).
* **Local Machine Audit**: Docker execution is marked **BLOCKED / UNVERIFIED locally** on this development machine because Docker is not installed on the current Windows host. All latency and RAM figures reported above are local non-container Python host measurements.

---

## Local Setup & Quickstart

### Prerequisites
- Python 3.10+
- Node.js 18+ (for frontend)

### Backend Setup
```bash
cd trustlearn-mvp
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

### Running Test Suite & Evaluations
```bash
# Run all 138 unit and integration tests
pytest -v

# Run PS-2 Evaluation Harness
python scripts/eval_ps2.py

# Run PS-4 Evaluation Harness
python scripts/eval_ps4.py
```

### Running with Docker (On a Docker-Enabled Machine)
```bash
docker compose up --build -d
curl http://localhost:8000/api/v1/health
```

---

## System Constraints & Guarantees

* **Zero Paid / External APIs**: 100% self-contained local algorithms.
* **Zero GPU Requirement**: Optimized for standard CPU execution.
* **Data Privacy**: Local dataset processing; no private student or curriculum data leaves the environment.
* **Anti-Data Leakage**: Production services strictly access runtime catalogs and never touch benchmark test datasets.
