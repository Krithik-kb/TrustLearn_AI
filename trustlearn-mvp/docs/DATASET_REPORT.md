# TrustLearn MVP Dataset Summary Report

This report presents empirical statistics and distributions computed directly from the generated datasets in `datasets/`.

---

## 📊 Summary Metrics

| Dataset Name | Filename | Record Count | Synthetic Status |
| :--- | :--- | :--- | :--- |
| **Topics** | `topics.csv` | **12** | 100% Curriculum Defined |
| **Students** | `students.csv` | **35** | 100% Synthetic |
| **Student Topic Performance** | `student_topic_performance.csv` | **210** | 100% Synthetic |
| **Learning Content** | `learning_content.csv` | **50** | 42 Synthetic (84.0%), 8 External Source-Based (16.0%) |
| **Evidence Corpus** | `evidence.csv` | **25** | 12 Synthetic (48.0%), 13 External Source-Based (52.0%) |
| **Verification Benchmark** | `verification_benchmark.csv` | **30** | 100% Hand-crafted Ground Truth |
| **Total Database Records** | — | **362** | — |

---

## 📈 Detailed Data Distributions

### 1. Mastery Level Distribution (`student_topic_performance.csv`)
- **Weakness (< 60%):** 41 (19.5%)
- **Developing (60–79.9%):** 87 (41.4%)
- **Mastery (≥ 80%):** 82 (39.0%)

### 2. Verification Benchmark Ground-Truth Labels (`verification_benchmark.csv`)
- **SUPPORTED:** 12 (40.0%)
- **CONTRADICTED:** 8 (26.7%)
- **PARTIALLY_SUPPORTED:** 5 (16.7%)
- **INSUFFICIENT_EVIDENCE:** 5 (16.7%)

### 3. Difficulty Breakdown Across Datasets
- **Topics Difficulty:**
  - Easy: 3 (25.0%)
  - Medium: 6 (50.0%)
  - Hard: 3 (25.0%)
- **Learning Content Difficulty:**
  - Beginner: 12 (24.0%)
  - Intermediate: 26 (52.0%)
  - Advanced: 12 (24.0%)
- **Verification Benchmark Difficulty:**
  - Easy: 11 (36.7%)
  - Medium: 12 (40.0%)
  - Hard: 7 (23.3%)

---

## 🛡️ Anti-Hallucination & Provenance Audit

- **Total External Source-Based Evidence Records:** 13 records
- **Sources Used:** Wikipedia (CS Data Structures & Algorithms articles), Python Official Documentation, NIST Dictionary of Algorithms and Data Structures.
- **Fabricated URLs Count:** **0** (All synthetic evidence records strictly have empty `source_url=""` and `synthetic=true`).
- **Foreign Key Integrity Violations:** **0** (Verified via automated Pytest validation suite `tests/test_datasets.py`).
