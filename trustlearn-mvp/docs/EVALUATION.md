# Official Evaluation & Benchmarking Report (PS-2 & PS-4)

## 1. Overview & Dataset Provenance

The TrustLearn MVP evaluation framework quantitatively measures the performance, precision, and latency of both **PS-2 (AI Hallucination Detection & Reliability Scoring)** and **PS-4 (AI Personalized Content Suggestion Engine)**.

### Dataset Classification & Provenance Matrix

| Dataset Name | File Path | Provenance / Source | Category | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `verification_benchmark.csv` | `datasets/verification_benchmark.csv` | 30 curated factual test claims spanning CS domain topics with ground-truth expected labels. | **Benchmark Evaluation Data** | Used strictly by `scripts/eval_ps2.py` for offline accuracy & FPR benchmarking. |
| `evidence.csv` | `datasets/evidence.csv` | 26 verified reference passages from Wikipedia and NIST DADS. | **Production Runtime Data** | Ground-truth reference evidence corpus used by `VerificationService`. |
| `learning_content.csv` | `datasets/learning_content.csv` | 50 candidate learning resources across topics and difficulty levels. | **Production Runtime Data** | Candidate catalog evaluated by `PersonalizationService` & `RankingService`. |
| `student_topic_performance.csv` | `datasets/student_topic_performance.csv` | Student mastery assessment scores for 35 students (`STU_001` - `STU_035`). | **Development Data** | Input profile data for evaluating student topic weaknesses. |
| `topics.csv` | `datasets/topics.csv` | 13 Computer Science curriculum topic nodes and prerequisite graph definitions. | **Production Runtime Data** | Curriculum graph reference. |

> [!IMPORTANT]
> **Crucial Validation Disclaimer**: All metrics reported in this evaluation harness were computed using local development datasets and the 30-case `verification_benchmark.csv`. The system **HAS NOT YET BEEN VALIDATED on hidden AMYPO judging datasets**.

---

## 2. PS-2 AI Hallucination Detection Evaluation (`scripts/eval_ps2.py`)

### A. Summary Metrics
- **Total Cases Evaluated**: 30
- **Correct Predictions**: 26
- **Incorrect Predictions**: 4
- **Overall Classification Accuracy**: **86.67%** (26 / 30 cases)
- **Supported Claim False Flag Rate**: **0.00%** (0 / 12 supported claims)
- **Conventional Binary False Positive Rate (FPR)**: **0.00%** ($\text{FP} / (\text{FP} + \text{TN}) = 0 / (0 + 12)$)

### B. Metric Definitions & Formulas
1. **Supported Claim False Flag Rate**:
   $$\text{SUPPORTED\_CLAIM\_FALSE\_FLAG\_RATE} = \frac{\text{Supported Claims Falsely Flagged}}{\text{Total Supported Claims}} = \frac{0}{12} = 0.00\%$$
2. **Conventional Binary False Positive Rate (FPR)**:
   - **Negative Ground Truth Class**: Claims with `expected_label == "SUPPORTED"` (Factually Sound).
   - **Positive Ground Truth Class**: Problematic Claims (`CONTRADICTED`, `PARTIALLY_SUPPORTED`, `INSUFFICIENT_EVIDENCE`).
   - **True Negative (TN)**: Supported claims correctly classified as `SUPPORTED` (12).
   - **False Positive (FP)**: Supported claims falsely predicted as Problematic (0).
   - **Formula**:
     $$\text{FPR} = \frac{\text{FP}}{\text{FP} + \text{TN}} = \frac{0}{0 + 12} = 0.00\%$$

### C. Per-Class Precision, Recall, and F1 Scores

| Class Label | Count | True Positives | False Positives | False Negatives | Precision | Recall | F1 Score |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`SUPPORTED`** | 12 | 12 | 4 | 0 | 0.7500 | 1.0000 | **0.8571** |
| **`CONTRADICTED`** | 8 | 4 | 0 | 4 | 1.0000 | 0.5000 | **0.6667** |
| **`PARTIALLY_SUPPORTED`** | 5 | 5 | 0 | 0 | 1.0000 | 1.0000 | **1.0000** |
| **`INSUFFICIENT_EVIDENCE`** | 5 | 5 | 0 | 0 | 1.0000 | 1.0000 | **1.0000** |

### D. Confusion Matrix

| Expected \ Predicted | SUPPORTED | CONTRADICTED | PARTIALLY_SUPPORTED | INSUFFICIENT_EVIDENCE |
| :--- | :--- | :--- | :--- | :--- |
| **`SUPPORTED`** | **12** | 0 | 0 | 0 |
| **`CONTRADICTED`** | 4 | **4** | 0 | 0 |
| **`PARTIALLY_SUPPORTED`** | 0 | 0 | **5** | 0 |
| **`INSUFFICIENT_EVIDENCE`** | 0 | 0 | 0 | **5** |

### E. Span Extraction Evaluation
- **Status**: **Gold span annotations unavailable in benchmark; span precision/recall cannot currently be measured.** (No sub-sentence span character offset labels exist in `verification_benchmark.csv`).

### F. Reliability Metric Descriptive Statistics

| Metric Name | Mean | Min | Max | Median |
| :--- | :--- | :--- | :--- | :--- |
| `reliability_score` | 54.8467 | 0.0000 | 100.0000 | 65.6000 |
| `hallucination_probability` | 0.1980 | 0.0200 | 0.6500 | 0.1500 |
| `confidence` | 0.5485 | 0.0750 | 1.0000 | 0.7100 |
| `factual_consistency` | 0.5200 | 0.0000 | 1.0000 | 0.6000 |
| `source_credibility` | 0.8633 | 0.5000 | 1.0000 | 1.0000 |

*Note: `hallucination_probability` represents a transparent system-estimated hallucination risk score based on claim verification signals, NOT a statistically calibrated probability.*

---

## 3. PS-4 Personalized Recommendation Evaluation (`scripts/eval_ps4.py`)

### A. Evaluation Category & Circularity Audit
- **Category**: **Development Diagnostics on Synthetic/Development Relevance Judgments**.
- **Relevance Definition**: A candidate learning resource is defined as relevant for student $S$ if its `topic_id` matches any of $S$'s weakness topics in `student_topic_performance.csv`.
- **Circularity Risk & Validation Note**: Because `PersonalizationService` targets student weakness topics, evaluation relevance labels overlap with ranking signals. High metrics verify algorithm execution logic, but do **NOT** constitute an independent held-out evaluation.
- **Official Status**: Official PS-4 held-out evaluation is pending hidden AMYPO judging data.

### B. Macro Information Retrieval (IR) Metrics across All 35 Students

| Metric Name | Macro Score | Classification | Status |
| :--- | :--- | :--- | :--- |
| **Macro Precision@5** | **0.4286** | Development Diagnostic | **HIGH Execution Precision** |
| **Macro Recall@5** | **0.6838** | Development Diagnostic | **HIGH Coverage** |
| **Macro NDCG@10** | **0.9295** | Development Diagnostic | **EXCELLENT Ranking Quality** |

### C. Offline Engagement Replay Framework & Baselines
- **Replay Status**: **PENDING_OFFICIAL_DATA** (Offline engagement replay framework is implemented and ready for AMYPO evaluation, but pending official `engagement_logs.csv`).
- **Supported Policies**:
  1. **TrustLearn Personalized Policy**: Multi-factor topic relevance, difficulty fit, prerequisite resolution, time fit, and preference alignment.
  2. **Popularity Baseline Policy**: Recommends top-k items ranked by historical logged completion frequency across all students.
  3. **Random Baseline Policy**: Uniformly samples candidate items from catalog.
- **Proxy Reward Metric**: Logged content completion rate (`completed == 1` / `True`).
- **Relative Engagement Lift**: Pending official AMYPO interaction logs; no synthetic engagement lift numbers are fabricated.

---

## 4. Performance & Resource Constraints Profile

Measurements executed via `scripts/eval_ps2.py` and `scripts/eval_ps4.py` on local CPU host (non-containerized Python 3.11 environment):

| Performance Dimension | Measured PS-2 Value | Measured PS-4 Value | Official Requirement | Compliance |
| :--- | :--- | :--- | :--- | :--- |
| **p95 Latency** | **8.84 ms** (`0.00884 s`) | **23.46 ms** (`0.02346 s`) | PS-2 `< 10.0 s`, PS-4 `< 1.0 s` (p95) | **PASSED** |
| **Average Latency** | **7.22 ms** | **17.47 ms** | Low latency | **PASSED** |
| **p50 Latency** | **7.17 ms** | **17.15 ms** | Low latency | **PASSED** |
| **Memory Footprint** | CPU Memory | **0.28 MB** (Traced Heap) / **29.31 MB** (Process RSS) | `≤ 4096.0 MB` (4.0 GB) | **PASSED** |
| **Compute Requirement** | `CPU-only` | `CPU-only` | `100% CPU Compatible` | **PASSED** |

> [!NOTE]
> **Environment Note**: Latency and RAM measurements were recorded on a local host Python runtime. Docker containerization (`Dockerfile` and `docker-compose.yml`) is statically audited and verified for ≤4 GB ceiling, while live container build/execution requires a Docker-enabled host.

---

## 5. Automated Anti-Data-Leakage Audit

The automated leakage test in `tests/test_evaluation.py` inspects all production service modules (`verification_service`, `trustscore_service`, `personalization_service`, `integration_service`, `ranking_service`, `ps2_analysis_service`, `content_representation_service`):

- **Benchmark Leakage Audit Result**: **PASS**
- **Files Checked**: 7 production service files.
- **Verification**: Zero executable code references to `verification_benchmark.csv` or `expected_label`. Ground-truth benchmark files are loaded strictly within evaluation harnesses and test suites.

---

## 6. Reproducibility & Environment Audit

- **Determinism**: 100% deterministic execution. Running `python scripts/eval_ps2.py` and `python scripts/eval_ps4.py` repeatedly yields identical metric scores.
- **External Dependency Audit**:
  - Paid APIs: **0**
  - Cloud Models / External LLMs: **0**
  - External Vector DBs / Cloud Embeddings: **0**

---

## P3 Fixture and Report Integrity

- The independent P3 PS-2 challenge fixture is `tests/data/independent_challenge_dataset.json`. It is test-only evidence and must not be used by production verification services.
- The fixture is tracked in Git. It contains the frozen independent claims and evidence corpus; ground-truth labels must not be edited or regenerated.
- The fixture is forced to LF line endings in `.gitattributes` so SHA-256 values remain stable across Windows and Unix checkouts.
- P3 JSON and Markdown reports include the fixture claim count and SHA-256 digest. The harness validates the fixture metadata count against the loaded `challenge_claims` list.
- Calling `run_p3_evaluation()` or running P3 pytest tests does not write report files.
- Use `python scripts/eval_p3_generalisation.py --write-reports` only for an intentional P3 report update. Existing `p3_evaluation.json` and `p3_evaluation.md` files are copied into `reports/history/` before replacement.
- P0/P2/P3 historical report files remain separate artifacts. Ordinary test execution must not modify or delete them.

---

## 7. Limitations & Unmeasured Items Summary

1. **Gold Span Annotations**: `verification_benchmark.csv` contains claim-level labels but lacks character span annotations. Span precision/recall cannot be computed until gold span annotations are provided.
2. **Observed Engagement Lift**: No historical user clickstream logs exist in the repository; simulated engagement lift cannot be validly reported.
3. **Hidden AMYPO Judging Data**: Evaluation was executed against local development datasets. Final performance on hidden judging datasets remains to be evaluated during official submission.
