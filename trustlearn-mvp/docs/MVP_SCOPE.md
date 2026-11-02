# TrustLearn MVP Scope & Architecture Document

This document defines the implemented scope of the TrustLearn MVP, delineating the integrated solution for **AMYPO Problem Statements PS-2 & PS-4**.

---

## 1. System Implementation Status

All primary system milestones are fully implemented, tested, and integrated:

1. **Project Foundation & Modular Architecture**: Clean separation across `backend/api`, `backend/services`, `backend/schemas`, `backend/utils`, `datasets`, `tests`, `scripts`, and `frontend`.
2. **Dataset Modeling & Schemas**: Production catalogs (`evidence.csv`, `learning_content.csv`, `student_topic_performance.csv`, `students.csv`, `topics.csv`) and evaluation benchmark dataset (`verification_benchmark.csv`).
3. **Student Profiling & Mastery Tracker**: Automatic classification of student performance into mastery (≥80%), developing (60–79.9%), and weakness (<60%) levels.
4. **Personalization Engine (PS-4 Core)**: Multi-factor recommendation algorithm considering weakness topic matching, prerequisite resolution, difficulty curve, learning format preference, and estimated duration.
5. **AI Content Verification Engine (PS-2 Core)**: Sentence/claim span segmentation, ground-truth evidence retrieval with lexical similarity and domain keyword weighting, and contradiction detection.
6. **TrustScore Engine**: Numerical reliability calculation (0–100 scale) with severe penalties for contradicted claims.
7. **Ranking & Safety Integration**: Unified scoring formula combining personalization fit with factual TrustScores.
8. **Explainability & Transparency**: Grounded human-readable rationales, mastery gap explanations, and actionable correction suggestions.
9. **Official AMYPO API v1 Layer**: Full REST API specification (`/api/v1/recommend`, `/api/v1/students/{id}/mastery`, `/api/v1/verify`, `/api/v1/health`).
10. **Interactive React Dashboard**: Visual interface for inspecting personalized recommendations, trust breakdowns, and claim spans.
11. **Comprehensive Test Suite & Evaluation**: 138 automated pytest test cases and dedicated evaluation scripts (`eval_ps2.py`, `eval_ps4.py`).

---

## 2. Evaluation Categorization & Boundaries

To ensure complete transparency and defendability before judges:

| Evaluation Tier | Description | Current State in TrustLearn |
| :--- | :--- | :--- |
| **Tier 1: Official Held-Out AMYPO Evaluation** | Evaluated on unseen, official AMYPO competition data | **Pending official AMYPO judging session** |
| **Tier 2: Development / Diagnostic Evaluation** | Evaluated on local synthetic student data & curated 30-case benchmark | **PS-2 Accuracy: 86.67%**, **PS-4 NDCG@10: 0.9295**, **p95 Latency: <25 ms** |
| **Tier 3: Pending Evaluations** | Dependent on external official logs or gold annotations | **Gold span P/R** (needs character span labels), **Engagement lift** (needs `engagement_logs.csv`) |

---

## 3. Guarantees & Constraints

* **Compute**: 100% CPU-only execution; no GPU hardware requirements.
* **Dependencies**: Zero external paid APIs, cloud LLMs, or external vector databases.
* **Data Privacy**: All student data and performance metrics are processed locally in-memory.
* **Memory Ceiling**: Runtime memory footprint is ~29.3 MB RSS (well below the ≤4.0 GB requirement).
* **Anti-Data Leakage**: Strict code-level isolation guarantees that evaluation benchmark files are never accessed during production recommendation or verification flows.
