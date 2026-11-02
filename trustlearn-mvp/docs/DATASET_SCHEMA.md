# TrustLearn MVP Dataset Schema Specification

This document provides a detailed specification of all dataset files in `datasets/`, including their purpose, fields, data types, validation constraints, and relational mappings.

---

## 1. `topics.csv`
**Purpose:** Defines the core Computer Science learning topics, difficulty tiers, and prerequisite relationships.

| Field Name | Type | Key | Allowed Values / Format | Description & Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `topic_id` | String | PK | `TOPIC_001` to `TOPIC_999` | Unique identifier for each CS topic. |
| `topic_name` | String | | Plain text | Human-readable topic title (e.g., "Arrays", "Stacks"). |
| `subject` | String | | Plain text | Broader CS domain (e.g., "Data Structures", "Algorithms"). |
| `description` | String | | Plain text | Conceptual summary of the topic. |
| `difficulty` | Enum | | `easy`, `medium`, `hard` | Baseline difficulty rating. |
| `prerequisite_topic_ids` | String | FK | Pipe-separated `topic_id`s (e.g., `TOPIC_001\|TOPIC_006`) or empty | List of required prerequisite topics forming a Directed Acyclic Graph (DAG). |

---

## 2. `students.csv`
**Purpose:** Stores baseline student metadata, academic progress, and learning preferences.

| Field Name | Type | Key | Allowed Values / Format | Description & Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `student_id` | String | PK | `STU_001` to `STU_999` | Unique identifier for each student. |
| `name` | String | | Plain text | Student name. |
| `course` | String | | Plain text | Degree program (e.g., "Computer Science"). |
| `semester` | Integer | | `1` to `8` | Academic semester level. |
| `overall_score` | Float | | `0.0` to `100.0` | Global academic performance score percentage. |
| `learning_preference` | Enum | | `visual`, `textual`, `interactive`, `video`, `practice-oriented` | Preferred modality of learning content. |
| `time_available_minutes` | Integer | | `> 0` | Available study session duration in minutes. |
| `programming_experience` | Enum | | `beginner`, `intermediate`, `advanced` | Self-assessed coding background. |
| `synthetic` | Boolean | | `true`, `false` | Explicit indicator that data was synthetically generated. |

---

## 3. `student_topic_performance.csv`
**Purpose:** Captures granular performance and mastery levels per student per topic.

| Field Name | Type | Key | Allowed Values / Format | Description & Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `student_id` | String | FK | Valid `student_id` from `students.csv` | Student associated with the record. |
| `topic_id` | String | FK | Valid `topic_id` from `topics.csv` | Topic evaluated. |
| `assessment_score` | Float | | `0.0` to `100.0` | Measured score percentage on topic assessments. |
| `mastery_level` | Enum | | `weakness` (<60.0), `developing` (60-79.9), `mastery` (>=80.0) | Categorical mastery rating aligned strictly with score. |
| `questions_attempted` | Integer | | `> 0` | Total diagnostic assessment questions attempted. |
| `questions_correct` | Integer | | `0` to `questions_attempted` | Number of correct assessment responses. |

---

## 4. `learning_content.csv`
**Purpose:** Candidate educational materials available for recommendation by PS-4.

| Field Name | Type | Key | Allowed Values / Format | Description & Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `content_id` | String | PK | `CNT_001` to `CNT_999` | Unique identifier for learning content. |
| `title` | String | | Plain text | Title of the learning resource. |
| `topic_id` | String | FK | Valid `topic_id` from `topics.csv` | Associated topic covered by content. |
| `content_type` | Enum | | `article`, `video`, `tutorial`, `practice`, `quiz` | Pedagogical format of the resource. |
| `difficulty` | Enum | | `beginner`, `intermediate`, `advanced` | Target student expertise level. |
| `estimated_minutes` | Integer | | `> 0` | Estimated completion duration in minutes. |
| `description` | String | | Plain text | Detailed summary of content material. |
| `learning_objective` | String | | Plain text | Specific skill or knowledge goal. |
| `source_type` | String | | `official_docs`, `encyclopedia`, `synthetic`, etc. | Classification of material origin. |
| `source_name` | String | | Plain text | Publisher or organization name. |
| `source_url` | String | | Valid URL if `synthetic=false`, else empty `""` | Direct web link (Must NOT be fake/invented). |
| `synthetic` | Boolean | | `true`, `false` | Distinguishes synthetic content from verified external content. |

---

## 5. `evidence.csv`
**Purpose:** Ground-truth reference passages and factual evidence used by PS-2 to verify learning claims.

| Field Name | Type | Key | Allowed Values / Format | Description & Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `evidence_id` | String | PK | `EVD_001` to `EVD_999` | Unique identifier for evidence record. |
| `topic_id` | String | FK | Valid `topic_id` from `topics.csv` | Topic domain of the evidence. |
| `claim` | String | | Plain text | Summarized core factual assertion. |
| `evidence_text` | String | | Plain text | Exact reference text passage from authoritative source. |
| `source_name` | String | | Plain text | Name of source institution or publication. |
| `source_url` | String | | Valid URL if `synthetic=false`, else empty `""` | Reference source URL (Strict anti-hallucination rule: no fake URLs). |
| `source_type` | String | | `official_docs`, `encyclopedia`, `synthetic_curriculum`, etc. | Category of source material. |
| `source_authority` | Enum | | `high`, `medium`, `low` | Trustworthiness weighting of the source. |
| `retrieved_or_accessed_date` | String | | `YYYY-MM-DD` or empty `""` | Date evidence was accessed/retrieved. |
| `synthetic` | Boolean | | `true`, `false` | Explicit indicator if evidence passage is synthetic or source-based. |

---

## 6. `verification_benchmark.csv`
**Purpose:** Benchmark test cases for evaluating future PS-2 hallucination detection and claim verification logic.

| Field Name | Type | Key | Allowed Values / Format | Description & Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `benchmark_id` | String | PK | `BMK_001` to `BMK_999` | Unique identifier for test benchmark case. |
| `topic_id` | String | FK | Valid `topic_id` from `topics.csv` | Topic domain of the benchmark test case. |
| `claim` | String | | Plain text | Candidate claim statement to be evaluated by system under test. |
| `expected_label` | Enum | | `SUPPORTED`, `CONTRADICTED`, `PARTIALLY_SUPPORTED`, `INSUFFICIENT_EVIDENCE` | Ground-truth verification label for evaluation only. |
| `evidence_id` | String | FK | Valid `evidence_id` from `evidence.csv` | Reference evidence ID against which claim is tested. |
| `difficulty` | Enum | | `easy`, `medium`, `hard` | Complexity of detecting the factual alignment. |
| `reason` | String | | Plain text | Explanation justifying the ground-truth expected label. |

---

## 🔗 Relational Diagram

```text
students.csv (student_id)
      │
      ▼
student_topic_performance.csv ◄─── topics.csv (topic_id)
                                         │
       ┌─────────────────────────────────┼─────────────────────────────────┐
       ▼                                 ▼                                 ▼
learning_content.csv               evidence.csv              verification_benchmark.csv
    (topic_id)                 (topic_id, evidence_id)  (topic_id, evidence_id)
```
