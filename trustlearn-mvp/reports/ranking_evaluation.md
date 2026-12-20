# M6/M7 Ranking & Safety Evaluation Report

## 1. Scope & Student Coverage
- **Students Evaluated**: 35 (`STU_001`–`STU_035`)
- **Candidates Evaluated per Student**: 11 (385 total evaluations)

## 2. Safety Suppression Metrics
- **Contradicted Items Evaluated**: 35 (including 22 where personalization score >= 0.70)
- **Contradicted Items Never Classified READY**: 35 / 35
- **Contradicted Suppression Rate (Ranked Below Trusted Items)**: **100.00%** (22 / 22 high-personalization contradicted items suppressed)
- **Contradicted Items Appearing in Top-5**: **0**
- **Unsafe Items Surviving Above Trusted Items**: **0**
- **Safety Penalty Consistency Rate**: **100.00%**

## 3. READY Recommendation Quality
- **Students with >= 1 READY Candidate**: 34 / 35
- **Students with No READY Candidates**: 1 (STU_010)
- **READY Top-1 Rate (When Available)**: **100.00%**
- **READY Outranks Lower-Trust/Unsafe Rate**: **100.00%**

## 4. Ranking Quality & Limitations
- Independent held-out human relevance judgments for M7 (P@5, R@5, NDCG@10) are not present in learning_content.csv (which has no claims column or independent relevance labels); no synthetic relevance labels are fabricated here. Synthetic weakness-derived IR diagnostics for PS-4 alone are reported with circularity disclosures in scripts/eval_ps4.py.

## 5. Latency Profile
- **Mean**: `1379.8 ms` | **Median**: `1383.81 ms` | **p95**: `1722.09 ms` | **Max**: `1730.23 ms`

---
*Report generated deterministically by `scripts/eval_ranking.py`.*
