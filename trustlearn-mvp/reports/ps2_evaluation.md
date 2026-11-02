# PS-2 Official Verification Evaluation Report

## 1. Executive Summary & Dataset Provenance
- **Dataset Evaluated**: `verification_benchmark.csv` (Curated 30-case benchmark evaluation test suite spanning 4 expected verification classes.)
- **Dataset Category**: `benchmark_evaluation_data`
- **Validation Note**: Evaluated on local 30-case benchmark; HAS NOT YET BEEN VALIDATED on hidden AMYPO judging dataset.
- **Total Cases Evaluated**: 30
- **Correct Predictions**: 26
- **Incorrect Predictions**: 4
- **Overall Classification Accuracy**: **86.67%**
- **Supported Claim False Flag Rate**: **0.00%**
- **Conventional Binary False Positive Rate (FPR)**: **0.00%** (Conventional Binary FPR = FP / (FP + TN) where Negative Class = SUPPORTED (Factually Sound) and Positive Class = Problematic.)

---

## 2. Per-Class Performance Metrics

| Class Label | Count | Precision | Recall | F1 Score |
| :--- | :--- | :--- | :--- | :--- |
| `SUPPORTED` | 12 | 0.7500 | 1.0000 | **0.8571** |
| `CONTRADICTED` | 8 | 1.0000 | 0.5000 | **0.6667** |
| `PARTIALLY_SUPPORTED` | 5 | 1.0000 | 1.0000 | **1.0000** |
| `INSUFFICIENT_EVIDENCE` | 5 | 1.0000 | 1.0000 | **1.0000** |

---

## 3. Confusion Matrix

| Expected \ Predicted | SUPPORTED | CONTRADICTED | PARTIALLY_SUPPORTED | INSUFFICIENT_EVIDENCE |
| :--- | :--- | :--- | :--- | :--- |
| **SUPPORTED** | 12 | 0 | 0 | 0 |
| **CONTRADICTED** | 4 | 4 | 0 | 0 |
| **PARTIALLY_SUPPORTED** | 0 | 0 | 5 | 0 |
| **INSUFFICIENT_EVIDENCE** | 0 | 0 | 0 | 5 |

---

## 4. Span Extraction & Reliability Metric Statistics

### Span Extraction Evaluation
- **Status**: Gold span annotations unavailable in benchmark; span precision/recall cannot currently be measured.

### Descriptive Statistics across Evaluated Claims

| Metric Name | Mean | Min | Max | Median |
| :--- | :--- | :--- | :--- | :--- |
| `reliability_score` | 54.7167 | 0.0000 | 95.4000 | 65.6000 |
| `hallucination_probability` | 0.1980 | 0.0200 | 0.6500 | 0.1500 |
| `confidence` | 0.5478 | 0.0750 | 0.9692 | 0.7100 |
| `factual_consistency` | 0.5200 | 0.0000 | 1.0000 | 0.6000 |
| `source_credibility` | 0.8633 | 0.5000 | 1.0000 | 1.0000 |

*Disclaimer: hallucination_probability represents a transparent system-estimated hallucination risk score, NOT a statistically calibrated probability.*

---

## 5. Latency & Performance Profile
- **Average Latency**: `3.52 ms`
- **p50 Latency**: `3.52 ms`
- **p95 Latency**: `3.98 ms` (`0.00398 seconds`)
- **p99 Latency**: `4.26 ms`
- **Official Requirement**: `< 10.0 seconds`
- **Compliance Status**: **PASSED** (p95 latency is 3.98 ms (0.00398 seconds), which easily satisfies the official PS-2 requirement of < 10.0 seconds.)

---

## 6. Error Analysis & Representative Failure Cases
Total Misclassified Cases: **4**

### [BMK_015] Binary search algorithm works efficiently on unsorted random arrays.
- **Topic ID**: `TOPIC_003` (Difficulty: `medium`)
- **Expected Label**: `CONTRADICTED`
- **Predicted Label**: `SUPPORTED` (Verdict: `partially_reliable`)
- **Reliability Score**: `63.7` | **Hallucination Risk**: `0.15`
- **Explanation**: The claim is supported by evidence EVD_005 (Wikipedia - Binary Search Algorithm). The reference evidence confirms: 'Binary search is a search algorithm that finds the position of a target value within a sorted array by comparing the target value to the middle element. Its time complexity is O(log n).'.

### [BMK_017] Hash table lookups take O(n^2) average time in standard hash maps.
- **Topic ID**: `TOPIC_005` (Difficulty: `medium`)
- **Expected Label**: `CONTRADICTED`
- **Predicted Label**: `SUPPORTED` (Verdict: `partially_reliable`)
- **Reliability Score**: `75.5` | **Hallucination Risk**: `0.02`
- **Explanation**: The claim is supported by evidence EVD_007 (Wikipedia - Hash Table). The reference evidence confirms: 'In a well-designed hash table, the average time complexity for lookups, insertions, and deletions is O(1), though worst-case complexity can degrade to O(n) upon hash collisions.'.

### [BMK_018] MergeSort has an average time complexity of O(1) constant time.
- **Topic ID**: `TOPIC_004` (Difficulty: `medium`)
- **Expected Label**: `CONTRADICTED`
- **Predicted Label**: `SUPPORTED` (Verdict: `partially_reliable`)
- **Reliability Score**: `78.4` | **Hallucination Risk**: `0.02`
- **Explanation**: The claim is supported by evidence EVD_002 (NIST Dictionary of Algorithms and Data Structures). The reference evidence confirms: 'Because the elements are stored contiguously, the memory address of any element can be computed directly from its index in O(1) time.'.

### [BMK_019] In a BST, left child nodes always hold values larger than the root parent node.
- **Topic ID**: `TOPIC_010` (Difficulty: `medium`)
- **Expected Label**: `CONTRADICTED`
- **Predicted Label**: `SUPPORTED` (Verdict: `unverifiable`)
- **Reliability Score**: `47.7` | **Hallucination Risk**: `0.35`
- **Explanation**: The claim is supported by evidence EVD_009 (Wikipedia - Binary Search Tree). The reference evidence confirms: 'A binary search tree (BST) is a rooted binary tree data structure whose internal nodes each store a key greater than all keys in the node's left subtree and less than those in its right subtree.'.

---
*Report automatically generated by `scripts/eval_ps2.py` without data leakage.*
