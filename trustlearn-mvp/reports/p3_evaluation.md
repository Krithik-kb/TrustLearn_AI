# P3 Independent Evaluation & Generalisation Report

## 1. PS-2 Independent Generalisation
- **72-Claim Challenge Accuracy**: 75.00% (54/72)
- **Macro F1**: 0.7328
- **Supported Claim FPR**: 3.85% | **Contradicted Recall**: 0.5652
- **Heuristic Calibration**: Brier=0.1624 | ECE=0.1894 (*Heuristic reliability_score/100 evaluated; NOT a statistically trained classifier.*)
- **P3 Edge-Case Suite**: 5/5 passed
- **Latency (ms)**: mean=38.97 | p50=33.77 | p95=76.2

## 2. PS-4 Unseen Generalisation & Adaptive Path
- **Production 12-Topic DAG Valid**: True
- **Unseen Math DAG Valid**: True | **Prerequisite Order Correct**: True
- **Reinforcement & Acceleration Roles**: True
- **Engagement-Aware Improvement**: True
- **Post-Assessment Adaptation**: True
- **Unseen P@5 / R@5 / NDCG@5 / Coverage**: 0.8 / 1.0 / 1.0 / 1.0

## 3. Compatibility & Resource Footprint
- **Cycle Detection**: True | **Invalid Dependency Detection**: True
- **Process RSS**: 86.09 MB
