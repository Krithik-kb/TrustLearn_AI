# TrustLearn Integration Layer Specification (M6)

This document specifies the design, decision states, API contracts, anti-data-leakage architecture, and independence principles for the **PS-2 + PS-4 Integration Layer (M6)** in TrustLearn MVP.

---

## 🎯 Purpose of Milestone 6

Milestone 6 integrates the two core signals of TrustLearn:
- **PS-4 (Personalization Engine):** Evaluates pedagogical suitability for a specific student (`Personalization Score`).
- **PS-2 (Verification & TrustScore Engine):** Evaluates evidence-backed factual reliability (`TrustScore`).

> [!IMPORTANT]
> **Core Architectural Principle:** Personalization Score and TrustScore **REMAIN INDEPENDENT AND SEPARATE**. They are NOT merged into a single opaque average. High personalization MUST NEVER hide or compensate for low trust or factual contradictions.

---

## 🏗️ Conceptual Architecture Diagram

```text
                                  TrustLearn
                                      │
            ┌─────────────────────────┴─────────────────────────┐
            │                                                   │
          PS-4                                                PS-2
   Personalization Engine                              Verification Engine
(Student Profile + Mastery)                            (Evidence + Provenance)
            │                                                   │
            ▼                                                   ▼
  Personalization Score                                     TrustScore
       [0.0 - 1.0]                                         [0.0 - 100.0]
            │                                                   │
            └─────────────────────────┬─────────────────────────┘
                                      │
                                      ▼
                            M6 INTEGRATION LAYER
                        (POST /integrate Endpoint)
                                      │
                                      ▼
                        Transparent Integration State &
                         Combined Deterministic Rationale
                                      │
                                      ▼
                             M7 RANKING ENGINE
                            (Future Milestone)
```

---

## 🚦 Integration States & Decision Conditions

The Integration Layer evaluates candidate content against deterministic thresholds:

| Integration State | Condition / Decision Rule | Description & Policy |
| :--- | :--- | :--- |
| **`READY`** | `Personalization >= 0.70` AND `TrustScore >= 70.0` AND `TrustStatus in {HIGH, MODERATE}` | **Ideal Match:** Content is pedagogically suitable for the student and factually reliable. |
| **`PERSONALIZED_LOW_TRUST`** | `Personalization >= 0.70` AND (`TrustScore < 70.0` or `TrustStatus in {LOW, VERY_LOW}`) | **Caution:** Content matches student learning needs, but reliability is low or unverified. Personalization does NOT override trust concerns. |
| **`TRUSTED_LOW_PERSONALIZATION`** | `Personalization < 0.70` AND `TrustScore >= 70.0` AND `TrustStatus in {HIGH, MODERATE}` | **Mismatch:** Content is factually reliable, but has low pedagogical alignment for the student's current mastery state. |
| **`LOW_PERSONALIZATION_LOW_TRUST`** | `Personalization < 0.70` AND (`TrustScore < 70.0` or `TrustStatus in {LOW, VERY_LOW}`) | **Unsuitable:** Content exhibits both low pedagogical alignment and low factual reliability. |
| **`CONTRADICTION_WARNING`** | ANY evaluated claim in content has `predicted_label == "CONTRADICTED"` or `contradiction_penalty > 0` | **Critical Warning:** Content contains factually contradicted assertions. High Personalization MUST NEVER override a contradiction warning. |
| **`CLAIM_DATA_UNAVAILABLE`** | `claims` list is empty OR `TrustStatus == "CLAIM_DATA_UNAVAILABLE"` | **Unverified State:** Factual claims data is unavailable. Preserves `0.0` trust without assuming reliability. |

---

## 📡 API Specification

### Endpoint: `POST /integrate`

#### Request Body (`IntegrationRequest`)
```json
{
  "student_id": "STU_001",
  "content_id": "CNT_002",
  "claims": [
    "A stack operates on a Last-In-First-Out (LIFO) order."
  ]
}
```

#### Response Output (`200 OK`) (`IntegrationResult`)
```json
{
  "student_id": "STU_001",
  "content_id": "CNT_002",
  "title": "Wikipedia Entry: Stack (Abstract Data Type)",
  "topic_id": "TOPIC_007",
  "topic_name": "Stacks",
  "personalization": {
    "score": 0.875,
    "factors": {
      "topic_relevance": 1.0,
      "difficulty_fit": 0.8,
      "prerequisite_relevance": 0.8,
      "time_fit": 1.0,
      "preference_match": 0.5
    },
    "explanation": "Recommended because this article on Stacks targets an identified primary weakness (assessment score: 50.0%). The intermediate difficulty provides moderate challenge. Additionally, the 15-minute length fits your 45-minute available session."
  },
  "trust": {
    "score": 98.5,
    "status": "HIGH_TRUST",
    "evidence_coverage": 1.0,
    "claims_evaluated": 1,
    "claim_results": [
      {
        "claim": "A stack operates on a Last-In-First-Out (LIFO) order.",
        "predicted_label": "SUPPORTED",
        "trust_score": 98.5,
        "evidence_support": 0.885,
        "evidence_relevance": 0.885,
        "source_authority": 0.94,
        "verification_consistency": 1.0,
        "contradiction_penalty": 0.0,
        "explanation": "Claim TrustScore: 98.5/100. Supported by relevant evidence from Wikipedia - Stack (abstract data type)."
      }
    ],
    "explanation": "TrustScore: 98.5/100 (HIGH_TRUST). Content claims are strongly supported by high-authority evidence with no contradictions."
  },
  "integration": {
    "status": "READY",
    "decision_basis": "High Personalization (0.8750) + High Trust (98.5/100).",
    "explanation": "Content is highly suitable for student STU_001 (Personalization Score: 0.8750) and verified as factually reliable (TrustScore: 98.5/100)."
  }
}
```

---

## 🛡️ Independence & Anti-Data-Leakage Isolation

1. **PS-4 / PS-2 Independence:** Changing student profile attributes does NOT alter PS-2 TrustScores. Changing claims/trust inputs does NOT alter PS-4 Personalization Scores.
2. **Anti-Data-Leakage Guarantee:** `IntegrationService` strictly invokes production services (`PersonalizationService` and `TrustScoreService`). It **DOES NOT** load or reference `datasets/verification_benchmark.csv` or `expected_label`.

---

## ⚠️ Known Limitations & Milestone Boundary

- **Ranking Excluded:** M6 evaluates single candidate content integration status. Sorting, top-K selection, and final multi-content ranking belong exclusively to Milestone 7.
- **Frontend Excluded:** UI visualization belongs to Milestone 8.
