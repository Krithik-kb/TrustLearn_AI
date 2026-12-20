# TrustLearn Model & Technique Card

**System Version:** `0.7.0`  
**Schema Version:** SQLite `v10`  
**Execution Profile:** Offline-first, CPU-only, zero paid/external LLM APIs, zero GPU requirement  
**Date:** 2026-12-20

---

## 1. System Purpose & Scope

TrustLearn combines two educational AI engines inside one self-hosted application:
- **PS-2 (Hallucination Detection & Verification):** Analyzes AI-generated or submitted educational text into claim-level units, retrieves evidence from a local curated corpus, checks polarity/negation/quantifiers/citations, computes a bounded reliability score (`0–100`), assigns a verdict, and outputs explainable flagged spans with correction suggestions.
- **PS-4 (Personalized Learning Recommendations):** Profiles students via mastery, server-graded assessments, goals, and engagement events; builds prerequisite-aware curriculum DAG paths; ranks learning content with PS-2 safety/TrustScore penalties; and provides human-readable recommendation rationales.

---

## 2. Algorithms & Techniques (Zero External AI APIs)

### PS-2 Verification Pipeline
| Stage | Module | Technique |
| :--- | :--- | :--- |
| Claim extraction & epistemic tagging | `backend/services/response_analyzer.py` | Rule/pattern-based sentence and clause segmentation with exact character offsets; maps spans to `FACT`, `OPINION`, `ASSUMPTION`, or `INFERENCE`. |
| Evidence retrieval | `backend/services/evidence_retriever.py` | Deterministic lexical, token-overlap, and canonical-entity retrieval with topic-aware boosting over `datasets/evidence.csv` (`95` records). |
| Clause verification & contradiction detection | `backend/services/clause_verifier.py`, `internal_contradiction_service.py` | Structured attribute/complexity comparison, negation/polarity inversion checks, quantifier restriction detection, and internal claim-vs-claim consistency checking. |
| Citation & URL validation | `backend/services/citation_validator.py`, `url_verification_service.py` | Regex/URI validation for inline URLs and explicit references checked against retrieved sources; SSRF-guarded external fetch when explicitly invoked. |
| Evidence sufficiency & TrustScore | `backend/services/evidence_sufficiency_service.py`, `trustscore_service.py` | Bounded heuristic aggregation (`0–100`) combining claim support ratio, contradiction penalties, citation issues, and source credibility metadata. |

### PS-4 Personalization & Ranking Pipeline
| Stage | Module | Technique |
| :--- | :--- | :--- |
| Content representation | `backend/services/content_representation_service.py` | Deterministic local TF-IDF / vector similarity computed over the active SQLite catalog. |
| Mastery adaptation | `backend/db/repositories.py` | Transactional server-graded quiz update: `40% previous mastery + 60% assessment score`, updating topic performance and overall score immediately. |
| Multi-factor personalization | `backend/services/personalization_service.py` | Weighted pedagogical scoring across weakness alignment, difficulty fit (`0.25`), prerequisite readiness, format preference, and duration fit. |
| Curriculum DAG & adaptation | `backend/services/curriculum_path_service.py` | Prerequisite graph validation (cycle and missing-dependency checks), reinforcement for struggling topics, acceleration for mastered topics, and engagement-based format affinity inference. |
| Unified safety-aware ranking | `backend/services/ranking_service.py` | Combines PS-4 pedagogical fit with PS-2 TrustScore and contradiction safety penalties to emit ranked recommendations with natural-language rationales. |

---

## 3. Datasets & Data Separation

| File | Records | Role | Runtime Access |
| :--- | ---: | :--- | :--- |
| `datasets/evidence.csv` | 95 | Production knowledge corpus (12 CS topics; NIST DADS, CP-Algorithms, OpenDSA, Python Docs, clearly labeled synthetic records) | Yes (read-only) |
| `datasets/students.csv` | 35 | Seeded student profiles (synthetic development data) | Seeded into SQLite |
| `datasets/topics.csv` | 12 | Curriculum topics with prerequisites | Seeded into SQLite |
| `datasets/learning_content.csv` | 50 | Learning resources with difficulty, format, duration | Seeded into SQLite |
| `datasets/student_topic_performance.csv` | 210 | Initial student-topic mastery scores | Seeded into SQLite |
| `datasets/questions.csv` | 36 | Curated MCQs across 12 topics for server-graded quizzes | Seeded into SQLite |
| `datasets/verification_benchmark.csv` | 30 | Frozen PS-2 v1 development benchmark | **Never** read at runtime |
| `datasets/verification_benchmark_v2.csv` | 32 | Frozen PS-2 v2 gold-span benchmark | **Never** read at runtime |
| `tests/data/independent_challenge_dataset.json` | 72 | Frozen independent challenge fixture | **Never** read at runtime |

Dynamic ingestion supports `DATASETS_DIR` environment overrides and canonical/alias filenames for evaluator-provided datasets.

---

## 4. Measured Performance & Resource Footprint

Measured on the live `trustlearn-mvp-backend` Docker container (`python:3.11-slim`, non-root `uid=999`, CPU-only, 2 GiB configured ceiling):
- **Memory (RAM):** `57.63 MiB` pre-load / `56.21 MiB` post-load (requirement: `<= 4 GB`).
- **PS-2 `/api/v1/verify` latency (20 calls):** mean `84.06 ms`, **P95 `98.15 ms`**, max `99.34 ms` (requirement: `< 10 s`).
- **PS-4 `/api/v1/recommend` latency (25 calls):** mean `45.81 ms`, **P95 `50.71 ms`**, max `53.32 ms` (requirement: `< 1 s`).
- **Offline eval RSS (`scripts/eval_p3_generalisation.py`):** `38.5 MB`.

---

## 5. Evaluation Summary & Calibration Disclaimer

- **PS-2 v1 (30 cases):** `96.67%` accuracy, `0.00%` supported FPR, `1.0000` contradicted recall.
- **PS-2 v2 (32 cases):** `100.00%` accuracy, `1.0000` exact-offset+label span F1.
- **PS-2 72-claim challenge (current code):** `83.33%` accuracy, `0.8148` macro F1, `5/5` edge cases. *(Note: historical `reports/p3_evaluation.md` preserves the earlier `75.00% / 0.7328` baseline.)*
- **PS-4 dev diagnostics:** P@5 `0.4286`, R@5 `0.6838`, NDCG@10 `0.9295`.
- **Official held-out evaluation:** Pending AMYPO datasets, independent relevance labels, 3-mentor human panel ratings, and real `engagement_logs.csv`.

> **Important Limitation — Heuristic Scores:** `reliability_score` and `hallucination_probability` are transparent rule-based risk estimates, **not** statistically calibrated probabilities from a trained classifier. Prior baseline calibration diagnostics reported `Brier=0.1624` and `ECE=0.1894` on the 72-claim fixture (`reports/p3_evaluation.md`).

---

## 6. Known Limitations

1. **No neural NLI / semantic embedding model:** Verification relies on deterministic lexical, entity, attribute, and contradiction heuristics; subtle cross-sentence paraphrases outside the 95-record corpus may be labeled `unverifiable` / `insufficient_evidence`.
2. **Epistemic classification coverage:** `FACT`/`OPINION`/`ASSUMPTION`/`INFERENCE` labeling exists in `response_analyzer.py` / `ps2_analysis_service.py`, but lacks a dedicated independent benchmark evaluating all four classes.
3. **Single-node architecture:** In-memory rate limiting and SQLite WAL assume a single backend worker process.
4. **External evaluation data:** Real AMYPO engagement lift, human mentor explainability scores, and hidden held-out test scores are not yet available and are never fabricated.
5. **Security boundary:** Local Docker deployment uses HTTP on `127.0.0.1:8000`; public internet deployment requires a real domain, TLS via `deploy/Caddyfile`, and populated secrets in `.env`.
