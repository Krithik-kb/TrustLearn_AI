# TrustLearn Recommendation Explainability & Decision Transparency (M8.2)

This document specifies the design, visual layout, backend field consumption, and decision transparency architecture for **Milestone 8.2 (Recommendation Explainability)** in TrustLearn MVP.

---

## 🎯 Purpose of Milestone 8.2

Milestone 8.2 transforms candidate recommendation cards from simple score displays into **transparent, explainable decisions**. Any jury member or student can click `🔍 Why this recommendation?` on any card to answer:

1. **Why is this content relevant to the student?** (PS-4 Personalization Engine)
2. **How trustworthy is its information?** (PS-2 Evidence Reliability Engine)
3. **Was any contradiction detected?** (`CONTRADICTION_WARNING` Safety Gate)
4. **Why did it receive this ranking & safety penalty?** (M7 Ranking Policy)
5. **Why was it classified under its specific decision state?** (`READY`, `PERSONALIZED_LOW_TRUST`, `TRUSTED_LOW_PERSONALIZATION`, `LOW_PERSONALIZATION_LOW_TRUST`, `CONTRADICTION_WARNING`, `CLAIM_DATA_UNAVAILABLE`)

---

## 🏗️ Explainability Architecture & Visual Layout

```text
┌────────────────────────────────────────────────────────────────────────┐
│ #1  Wikipedia Entry: Stack (Abstract Data Type)           READY 🟢     │
│                                                                        │
│ Personalization Score: 84.75%                                          │
│ TrustScore: 98.5 / 100                                                │
│ M7 Final Ranking Score: 91.63%                                         │
│                                                                        │
│ [ 🔍 Why this recommendation? ▲/▼ ]                                     │
├────────────────────────────────────────────────────────────────────────┤
│                                                                        │
│ 🔍 DECISION EXPLANATION & MULTI-ENGINE SIGNAL AUDIT                    │
│                                                                        │
│ ┌────────────────────────────────────────────────────────────────────┐ │
│ │ PS-4 — Personalization Engine ("Does this content fit student?")   │ │
│ │ Match: 84.75%                                                      │ │
│ │ Explanation: Recommended because this article on Stacks targets... │ │
│ │                                                                    │ │
│ │ Topic Relevance       ██████████ 100%                              │ │
│ │ Difficulty Fit        ████████░░  80%                              │ │
│ │ Prerequisite Fit      ████████░░  80%                              │ │
│ │ Time Session Fit      ██████████ 100%                              │ │
│ │ Format Preference     █████░░░░░  50%                              │ │
│ └────────────────────────────────────────────────────────────────────┘ │
│                                                                        │
│ ┌────────────────────────────────────────────────────────────────────┐ │
│ │ PS-2 — Evidence Reliability ("Can the information be trusted?")   │ │
│ │ TrustScore: 98.5 / 100 (HIGH_TRUST)                                │ │
│ │ Explanation: Content claims are strongly supported by evidence... │ │
│ │ Coverage: 100% (1 claims evaluated)                                │ │
│ └────────────────────────────────────────────────────────────────────┘ │
│                                                                        │
│ ┌────────────────────────────────────────────────────────────────────┐ │
│ │ Claim-Level Verification Audit & Evidence Provenance               │ │
│ │ ✓ "A stack operates on a Last-In-First-Out (LIFO) order."          │ │
│ │   Status: SUPPORTED                                                │ │
│ │   Support: 88% | Relevance: 88% | Authority: 94% | Consistency: 100%│ │
│ └────────────────────────────────────────────────────────────────────┘ │
│                                                                        │
│ ┌────────────────────────────────────────────────────────────────────┐ │
│ │ Final Recommendation & Decision Basis                              │ │
│ │ State: 🟢 READY                                                    │ │
│ │ Policy Summary: Ideal Match — High alignment & verified trust.     │ │
│ │ Base Score: 0.9163  |  Safety Penalty: -0.00  |  Final: 0.9163     │ │
│ │ Rationale: Top recommendation eligibility (score: 0.9163)...       │ │
│ └────────────────────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 📡 Backend Fields Consumed (No Frontend Recalculations)

The explainability layer displays **ONLY** values returned directly by the backend in `POST /rank` (`RankedResource.integration_detail`).

| Engine | Backend Schema Field | UI Representation |
| :--- | :--- | :--- |
| **PS-4** | `personalization_score` | Overall Personalization match percentage ($84.75\%$). |
| **PS-4** | `personalization.factors.topic_relevance` | Progress bar & score ($100\%$). |
| **PS-4** | `personalization.factors.difficulty_fit` | Progress bar & score ($80\%$). |
| **PS-4** | `personalization.factors.prerequisite_relevance` | Progress bar & score ($80\%$). |
| **PS-4** | `personalization.factors.time_fit` | Progress bar & score ($100\%$). |
| **PS-4** | `personalization.factors.preference_match` | Progress bar & score ($50\%$). |
| **PS-4** | `personalization.explanation` | Pedagogical suitability rationale. |
| **PS-2** | `trust_score` | Factual reliability score ($98.5 / 100$). |
| **PS-2** | `trust.status` | Color-coded status badge (`HIGH_TRUST`, `MODERATE_TRUST`, etc.). |
| **PS-2** | `trust.evidence_coverage` | Evidence coverage percentage. |
| **PS-2** | `trust.claim_results` | Per-claim verification audit cards. |
| **PS-2** | `trust.explanation` | Reliability summary rationale. |
| **M6/M7** | `integration_status` | Visual state badge (`READY`, `CONTRADICTION_WARNING`, etc.). |
| **M7** | `safety_penalty_applied` | Highlighted safety penalty tag (e.g. `-0.80`). |
| **M7** | `ranking_score` | Final ranking score ($91.63\%$). |
| **M7** | `ranking_reason` | Complete engine rationale. |

---

## 🚨 Decision State & Contradiction Handling

### 1. `CONTRADICTION_WARNING`
When a claim is contradicted by ground-truth evidence:
- Prominent red alert banner: `🚨 Contradiction Warning Detected`.
- Rationale: *"This content matches the student's learning needs, but the reliability engine detected conflicting evidence. Severe safety penalty (-0.80) applied to prevent recommending contradicted assertions."*

### 2. `CLAIM_DATA_UNAVAILABLE`
When no explicit claim data is provided for content:
- Grey warning box: `⚠️ Reliability Data Unavailable`.
- Explicitly states that content trustworthiness cannot be verified without claim data, preserving $0.0$ trust without assuming unverified reliability.

### 3. State Explanations
- **`READY`:** Ideal Match — High pedagogical alignment and verified factual reliability.
- **`PERSONALIZED_LOW_TRUST`:** Caution — Good learning fit, but reliability is below the trusted threshold.
- **`TRUSTED_LOW_PERSONALIZATION`:** Reliable content, but low pedagogical alignment for current student mastery state.
- **`LOW_PERSONALIZATION_LOW_TRUST`:** Low learning fit and low reliability.

---

## 🔒 Strict Compliance Guarantees

1. **Zero Fake AI:** No LLM API calls, no fake citations, no fake sources, and no frontend-only score calculations.
2. **Zero Backend Changes:** Protected scoring algorithms in `backend/services/` were unmodified.
3. **Frontend Build Passed:** `npm run build` completed cleanly in $230\text{ms}$ with 0 errors.
4. **Backend Regression Passed:** `pytest` executed with **94 passed** out of 94 tests.
