# PS-4 Recommendation Development Diagnostic Report

## 1. Executive Summary & Evaluation Category
- **Evaluation Category**: **Development Diagnostics on Synthetic/Development Relevance Judgments**
- **Dataset Evaluated**: `student_topic_performance.csv & learning_content.csv` (Synthetic student mastery assessment records and 50 candidate learning resources.)
- **Dataset Category**: `development_data`
- **Held-Out Evaluation Status**: **Official PS-4 held-out relevance evaluation is pending AMYPO-provided evaluation data.**
- **Relevance Judgment Source**: Derived directly from student assessment weakness & unresolved prerequisite topics in student_topic_performance.csv.
- **Circularity & Audit Note**: Relevance labels are derived from student weakness topics, which are also prioritized by PersonalizationService. High scores verify correct algorithm execution, but represent Development Diagnostics rather than held-out evaluation.

---

## 2. Development Diagnostic IR Metrics across All Students

| Metric Name | Value | Description | Diagnostic Assessment |
| :--- | :--- | :--- | :--- |
| **Macro Precision@5** | **0.4286** | Ratio of relevant items in top-5 recommendations | **HIGH** |
| **Macro Recall@5** | **0.6838** | Coverage of total available catalog relevant items | **HIGH** |
| **Macro NDCG@10** | **0.9295** | Normalized Discounted Cumulative Gain at rank 10 | **EXCELLENT** |

---

## 3. Offline Engagement Replay & Baselines

### Offline Engagement Replay Status
- **Replay Status**: `PENDING_OFFICIAL_DATA`
- **Evaluation Details**: Offline engagement replay framework is implemented and ready for AMYPO evaluation, but pending official engagement_logs.csv.
- **Supported Policies**:
  - `TrustLearn Recommendation Policy` (Deterministic multi-factor matching)
  - `Popularity Baseline Policy` (Frequency of logged completions)
  - `Random Baseline Policy` (Uniform random sampling)
- **Proxy Reward**: `Logged content completion rate (completed == 1 / True)`


---

## 4. Latency & Resource Footprint Profile

| Performance Dimension | Measured Value | Official Requirement | Compliance Status |
| :--- | :--- | :--- | :--- |
| **p95 Recommendation Latency** | `218.23 ms` (`0.21823 s`) | `< 1.0 second (1000 ms)` | **PASSED** (p95 recommendation latency is 218.23 ms (0.21823 seconds), which easily satisfies the official PS-4 requirement of < 1.0 second.) |
| **Average Recommendation Latency** | `165.63 ms` | Low latency | **PASSED** |
| **Incremental Traced Heap Alloc** | `0.21 MB` | `≤ 4096.0 MB` | **PASSED** |
| **Measured Process RSS Memory** | `116.82 MB` | `≤ 4096.0 MB` | **PASSED** |
| **Compute Requirement** | `CPU-only` | `100% CPU Compatible` | **PASSED** |

*Memory Measurement Method: incremental_traced_heap_alloc_mb measures Python heap memory allocated during recommendation execution (via tracemalloc); measured_process_rss_mb represents actual OS process Resident Set Size (RSS) / Working Set RAM. Both easily satisfy the <= 4096.0 MB (4.0 GB RAM) limit.*

---

## 5. Student-Level Evaluation Breakdown

| Student ID | Student Name | Precision@5 | Recall@5 | NDCG@10 | Top Weakness Topics |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `STU_001` | Aarav Sharma | 0.8000 | 0.2857 | **0.5638** | TOPIC_001, TOPIC_002, TOPIC_005 |
| `STU_002` | Ananya Verma | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_003` | Rohan Gupta | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_004` | Priya Patel | 0.8000 | 0.1667 | **0.7631** | TOPIC_001, TOPIC_006, TOPIC_007, TOPIC_009, TOPIC_010 |
| `STU_005` | Aditya Kumar | 0.8000 | 0.4000 | **0.8416** | TOPIC_001, TOPIC_006 |
| `STU_006` | Sneha Reddy | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_007` | Vikram Singh | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_008` | Kavya Nair | 1.0000 | 0.3125 | **0.9364** | TOPIC_001, TOPIC_002, TOPIC_008, TOPIC_011 |
| `STU_009` | Rahul Joshi | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_010` | Meera Iyer | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_011` | Siddharth Rao | 1.0000 | 0.2632 | **1.0000** | TOPIC_001, TOPIC_003, TOPIC_004, TOPIC_009, TOPIC_012 |
| `STU_012` | Diya Malhotra | 1.0000 | 0.5000 | **0.7223** | TOPIC_001, TOPIC_003 |
| `STU_013` | Devansh Mehta | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_014` | Ishita Saxena | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_015` | Arjun Bhat | 1.0000 | 0.2083 | **0.9364** | TOPIC_001, TOPIC_004, TOPIC_005, TOPIC_006, TOPIC_008 |
| `STU_016` | Riya Kapoor | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_017` | Kabir Das | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_018` | Tanvi Deshmukh | 1.0000 | 0.2000 | **0.8701** | TOPIC_001, TOPIC_006, TOPIC_007, TOPIC_009, TOPIC_010, TOPIC_012 |
| `STU_019` | Yash Wardhan | 1.0000 | 0.5000 | **0.9364** | TOPIC_001, TOPIC_009, TOPIC_012 |
| `STU_020` | Pooja Hegde | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_021` | Karan Agarwal | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_022` | Nisha Choudhury | 0.8000 | 0.4444 | **0.6755** | TOPIC_001, TOPIC_002 |
| `STU_023` | Aman Tripathi | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_024` | Shreya Pillai | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_025` | Harsh Vardhan | 1.0000 | 0.1786 | **0.8572** | TOPIC_001, TOPIC_002, TOPIC_003, TOPIC_004, TOPIC_006, TOPIC_007 |
| `STU_026` | Neha Kulkarni | 1.0000 | 0.3333 | **0.8643** | TOPIC_001, TOPIC_003, TOPIC_006 |
| `STU_027` | Varun Shenoy | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_028` | Simran Bajaj | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_029` | Manish Pandey | 1.0000 | 0.2500 | **1.0000** | TOPIC_006, TOPIC_007, TOPIC_008, TOPIC_010 |
| `STU_030` | Deepika Roy | 0.8000 | 0.4000 | **0.7631** | TOPIC_006, TOPIC_007 |
| `STU_031` | Gaurav Tiwari | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_032` | Bhavna Mishra | 1.0000 | 0.1562 | **1.0000** | TOPIC_001, TOPIC_006, TOPIC_007, TOPIC_008, TOPIC_009, TOPIC_010, TOPIC_011, TOPIC_012 |
| `STU_033` | Rishabh Bose | 1.0000 | 0.3333 | **0.8007** | TOPIC_001, TOPIC_003, TOPIC_009, TOPIC_012 |
| `STU_034` | Swati Nambiar | 0.0000 | 1.0000 | **1.0000** | None |
| `STU_035` | Utkarsh Srivastava | 0.0000 | 1.0000 | **1.0000** | None |

---
*Report automatically generated by `scripts/eval_ps4.py` without data leakage.*
