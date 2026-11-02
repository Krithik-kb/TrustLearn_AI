# TrustLearn Explainable Personalization Engine Specification (PS-4)

This document specifies the design, scoring formulas, prerequisite-aware recommendation pipeline, and API endpoints for the **Explainable Personalization Engine (PS-4)** in TrustLearn MVP.

---

## 🎯 Engine Overview

The Personalization Engine maps student mastery state, prerequisite topic relationships, difficulty levels, available session duration, and learning format preferences to candidate educational resources, producing a deterministic, normalized **Personalization Score** `[0.0 - 1.0]` and a human-readable explanation for every recommendation.

> [!IMPORTANT]
> **PS-4 / PS-2 Separation:** The Personalization Score evaluates *pedagogical fit for a specific student*. It does **NOT** measure content factual reliability or hallucination risk (which is handled separately by the PS-2 TrustScore Engine in future milestones).

---

## 🔄 Execution Pipeline

```text
Student ID (e.g., STU_001)
    │
    ▼
1. Fetch Student Profile & Performance Records
    │
    ▼
2. Classify Topic Mastery (Weakness / Developing / Mastery)
    │
    ▼
3. Analyze Topic Prerequisites (Identify Unresolved Foundational Prereqs)
    │
    ▼
4. Score Candidate Resources Across 5 Normalized Sub-Factors
    │
    ▼
5. Compute Weighted Personalization Score [0.0 - 1.0]
    │
    ▼
6. Generate Deterministic Human-Readable Explanations
    │
    ▼
7. Deterministic Ranking & Top-K Truncation
```

---

## 🧮 Personalization Scoring Architecture

### Centralized Factor Weights (`PERSONALIZATION_WEIGHTS`)

$$\text{Personalization Score} = \sum_{f} (\text{Factor Score}_f \times \text{Weight}_f)$$

| Sub-Factor Key | Weight | Range | Evaluation Logic |
| :--- | :--- | :--- | :--- |
| **`topic_relevance`** | **0.35** | `[0.0 - 1.0]` | `1.0` if topic is primary weakness (<60%); `0.95` if unresolved prerequisite; `0.75` if developing topic; `0.5` if unassessed; `0.2` if mastered. |
| **`difficulty_fit`** | **0.25** | `[0.0 - 1.0]` | Matches resource difficulty (`beginner`, `intermediate`, `advanced`) against student topic mastery level or general programming experience. |
| **`prerequisite_relevance`** | **0.15** | `[0.0 - 1.0]` | `1.0` if resource builds foundational prerequisite knowledge; `0.9` if all prerequisites satisfied; `0.3` if weak prerequisites remain unfulfilled. |
| **`time_fit`** | **0.15** | `[0.0 - 1.0]` | `1.0` if `estimated_minutes <= time_available_minutes`; else penalized proportionally: $\max(0.0, 1.0 - \frac{\text{excess}}{\text{time\_available}})$. |
| **`preference_match`** | **0.10** | `[0.0 - 1.0]` | `1.0` if `content_type` matches student `learning_preference` modality; `0.5` otherwise. |

Sum of factor weights: $0.35 + 0.25 + 0.15 + 0.15 + 0.10 = 1.00$.

---

## 🌳 Prerequisite-Aware Personalization Logic

The engine dynamically inspects `prerequisite_topic_ids` in `topics.csv` to ensure students do not attempt advanced material before mastering foundational dependencies.

### Algorithm Example:
- **Student Profile:** Weak in `Binary Search` (Topic 3).
- **Prerequisite Check:** `Binary Search` requires `Arrays` (Topic 1).
- **Mastery Check:** If student is also weak in `Arrays`, the engine flags `Arrays` as an **unresolved prerequisite**.
- **Action:** `Arrays` resources receive a boosted `topic_relevance` (0.95) and `prerequisite_relevance` (1.0), prioritizing foundational array mastery before advancing to binary search.

---

## 💬 Deterministic Rationale Generation

Every recommendation item includes a data-driven reason generated without LLMs or randomness:

### Example Explanation Output:
> *"Recommended because this article on Stacks targets an identified primary weakness (assessment score: 50.0%). The beginner difficulty matches your weakness recovery level. Additionally, the 15-minute length fits your 45-minute available session."*

---

## 📡 API Endpoints

### 1. GET `/recommendations/{student_id}`
- **Parameters:** `student_id` (Path, e.g. `STU_001`), `top_k` (Query, default: `5`, range `1-50`).
- **Response:** `200 OK` (`PersonalizationResponse` schema).

### 2. POST `/recommendations`
- **Request Body:**
  ```json
  {
    "student_id": "STU_001",
    "top_k": 5
  }
  ```
- **Response:** `200 OK` (`PersonalizationResponse` schema).

---

## 📋 JSON Response Example

```json
{
  "student_id": "STU_001",
  "student_name": "Aarav Sharma",
  "profile_summary": {
    "primary_weaknesses": ["TOPIC_002", "TOPIC_005"],
    "developing_topics": ["TOPIC_003", "TOPIC_004"],
    "mastered_topics": []
  },
  "total_candidates_evaluated": 50,
  "recommendations": [
    {
      "content_id": "CNT_005",
      "title": "NIST DADS: Hash Table Definition",
      "topic_id": "TOPIC_005",
      "topic_name": "Hashing",
      "content_type": "article",
      "difficulty": "intermediate",
      "estimated_minutes": 15,
      "personalization_score": 0.8875,
      "reason": "Recommended because this article on Hashing targets an identified primary weakness (assessment score: 50.0%). The intermediate difficulty provides moderate challenge. Additionally, the 15-minute length fits your 45-minute available session.",
      "factors": {
        "topic_relevance": 1.0,
        "difficulty_fit": 0.6,
        "prerequisite_relevance": 0.9,
        "time_fit": 1.0,
        "preference_match": 0.5
      }
    }
  ]
}
```
