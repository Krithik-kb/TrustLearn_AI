# TrustLearn Final Ranking Engine Specification (M7)

This document specifies the architecture, formula, safety gates, tie-breaking strategy, anti-data-leakage protections, and API contracts for the **M7 Final Ranking Engine** in TrustLearn MVP.

---

## 🎯 Purpose of Milestone 7

Milestone 7 extends the single-candidate integration evaluation of M6 into a **multi-resource ranking engine**. Given a target student and a set of candidate learning resources, M7 evaluates each candidate through the underlying PS-4 Personalization Engine, PS-2 TrustScore Engine, and M6 Integration Layer, producing a deterministic, safety-first ranked ordering.

---

## 🏗️ Architecture Overview

```text
             Candidate Resources
                     │
          ┌──────────┴──────────┐
          ↓                     ↓
        PS-4                   PS-2
 Personalization Engine  Verification & TrustScore Engine
          ↓                     ↓
 Personalization Score      TrustScore
     [0.0 - 1.0]           [0.0 - 100.0]
          │                     │
          └──────────┬──────────┘
                     ↓
                    M6
               Integration State
             (State Vocabulary)
                     │
                     ↓
               M7 RANKING
           (Safety Gates & Weights)
                     │
                     ↓
          Ordered Resources
           (Ranked List + Explanations)
                     │
                     ↓
                   M8
             Frontend / Demo
```

---

## ⚖️ Ranking Design Principles & Safety Hierarchy

### 1. Separate Signals Preserved
Personalization Score (`0.0–1.0`) and TrustScore (`0.0–100.0`) remain individually visible in every ranked item output. They are never blended into an opaque single score without transparent explanation.

### 2. Safety-First Hierarchy
Factual reliability operates as a **hard constraint / gate** rather than merely an additive feature:
- **`CONTRADICTION_WARNING`**: A candidate containing factually contradicted assertions receives a severe safety penalty (`-0.80`), ensuring it cannot be recommended as a top candidate regardless of how personalized it is for the student.
- **`PERSONALIZED_LOW_TRUST`**: Highly personalized content with low/unverified trust receives a safety penalty (`-0.25`). High student suitability cannot "buy back" factual unreliability.
- **`CLAIM_DATA_UNAVAILABLE`**: Missing claim evidence receives an uncertainty penalty (`-0.15`) without assuming reliability.
- **`READY`**: Candidate resources that are both pedagogically suitable and factually verified receive full base scores without safety penalties.

---

## 🧮 Deterministic Ranking Formula & Normalization

### Normalized Inputs
1. `normalized_personalization = personalization_score` ($[0.0, 1.0]$)
2. `normalized_trust = trust_score / 100.0` ($[0.0, 1.0]$)

### Base Ranking Score
$$\text{Base Score} = w_{\text{personalization}} \cdot \text{normalized\_personalization} + w_{\text{trust}} \cdot \text{normalized\_trust}$$

where:
- $w_{\text{personalization}} = 0.50$
- $w_{\text{trust}} = 0.50$

### Safety Penalties
$$\text{Final Ranking Score} = \max\left(0.0, \text{Base Score} - \text{Safety Penalty}\right)$$

| M6 Integration State | Safety Penalty | Rationale & Policy |
| :--- | :--- | :--- |
| **`CONTRADICTION_WARNING`** | `0.80` | Severe safety gate for factual contradiction. |
| **`PERSONALIZED_LOW_TRUST`** | `0.25` | Reliability concern limits recommendation priority. |
| **`LOW_PERSONALIZATION_LOW_TRUST`** | `0.35` | Combined pedagogical mismatch and reliability concern. |
| **`CLAIM_DATA_UNAVAILABLE`** | `0.15` | Uncertainty penalty for unverified claim data. |
| **`TRUSTED_LOW_PERSONALIZATION`** | `0.00` | Factually reliable; base score reflects low pedagogical fit. |
| **`READY`** | `0.00` | Full base score applies; eligible for top recommendation. |

---

## 🔒 Deterministic Tie-Breaking Strategy

To ensure 100% reproducible and deterministic ranking across runs:
Candidate items are sorted using a strict multi-key tie-breaker:
1. **Primary Key:** `final_ranking_score` (Descending)
2. **Secondary Key:** `trust_score` (Descending)
3. **Tertiary Key:** `personalization_score` (Descending)
4. **Quaternary Key:** `content_id` (Ascending lexicographical)

Randomness, timestamps, system clocks, and non-deterministic hashes are strictly forbidden.

---

## 📡 API Specification

### Endpoint: `POST /rank`

#### Request Body (`RankingRequest`)
```json
{
  "student_id": "STU_001",
  "candidates": [
    {
      "content_id": "CNT_002",
      "claims": [
        "A stack operates on a Last-In-First-Out (LIFO) order."
      ]
    },
    {
      "content_id": "CNT_008",
      "claims": [
        "A queue operates on a First-In-First-Out (FIFO) order."
      ]
    }
  ],
  "top_k": 2
}
```

#### Response Output (`200 OK`) (`RankingResponse`)
```json
{
  "student_id": "STU_001",
  "total_candidates_evaluated": 2,
  "ranked_resources": [
    {
      "rank": 1,
      "content_id": "CNT_002",
      "title": "Wikipedia Entry: Stack (Abstract Data Type)",
      "topic_id": "TOPIC_007",
      "topic_name": "Stacks",
      "personalization_score": 0.8475,
      "trust_score": 98.5,
      "integration_status": "READY",
      "ranking_score": 0.9163,
      "safety_penalty_applied": 0.0,
      "ranking_reason": "Top recommendation eligibility (score: 0.9163). High pedagogical alignment (Personalization: 0.8475) and verified factual reliability (TrustScore: 98.5/100)."
    },
    {
      "rank": 2,
      "content_id": "CNT_008",
      "title": "Queue Data Structure Tutorial",
      "topic_id": "TOPIC_008",
      "topic_name": "Queues",
      "personalization_score": 0.6125,
      "trust_score": 95.0,
      "integration_status": "TRUSTED_LOW_PERSONALIZATION",
      "ranking_score": 0.7813,
      "safety_penalty_applied": 0.0,
      "ranking_reason": "Ranked at score 0.7813 (Base: 0.7813). Factually reliable (TrustScore: 95.0/100), but has low pedagogical relevance for student's current mastery state (Personalization: 0.6125)."
    }
  ],
  "ranking_policy_summary": "Deterministic Safety-First Ranking Policy: Base Score = 0.50 * Personalization + 0.50 * (TrustScore / 100). Safety Penalties: CONTRADICTION_WARNING (-0.80), PERSONALIZED_LOW_TRUST (-0.25), LOW_PERSONALIZATION_LOW_TRUST (-0.35), CLAIM_DATA_UNAVAILABLE (-0.15). Tie-breaker: Ranking Score -> TrustScore -> Personalization Score -> Content ID (asc)."
}
```

---

## 🛡️ Anti-Data-Leakage Isolation

Production ranking code (`backend/services/ranking_service.py` and `backend/api/ranking.py`) operates exclusively on runtime inputs and production services. It **NEVER** loads, imports, or references `datasets/verification_benchmark.csv` or `expected_label`. Ground-truth benchmark data remains strictly isolated to offline evaluation and unit tests.

---

## ⚠️ Known Limitations & Milestone Boundaries

- **No LLMs / Dense Embeddings:** Ranking logic is 100% deterministic and explainable.
- **No Frontend UI:** Web interfaces and dashboards belong to Milestone 8.
