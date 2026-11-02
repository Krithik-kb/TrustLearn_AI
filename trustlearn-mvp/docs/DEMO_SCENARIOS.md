# TrustLearn Controlled Demonstration Scenarios Specification (M8.3)

This document specifies the controlled, dataset-backed demonstration scenarios, decision matrix, side-by-side candidate comparison, and jury presentation controls for **Milestone 8.3** in TrustLearn MVP.

---

## 🎯 Central Demonstration Principle

The primary thesis communicated by Milestone 8.3:

> **"Personalization alone is not enough — A learning resource should be personalized AND reliable, not personalized at the expense of reliability."**

A learning resource can be highly personalized for a student's learning gap, but if its information contains factual contradictions or unverified claims, it MUST NOT be recommended as a top candidate.

---

## 📐 1. Two-Dimensional Decision Framework

TrustLearn evaluates candidates along two independent dimensions before ranking:

1. **Dimension A — Personalization ("Does this content fit this student?"):** Evaluated by PS-4 Personalization Engine ($0.0 - 1.0$).
2. **Dimension B — Reliability ("Can the information in this content be trusted?"):** Evaluated by PS-2 Evidence Verification & TrustScore Engine ($0.0 - 100.0$).

```text
                       RELIABILITY
                    LOW           HIGH
                 ┌───────────┬───────────┐
                 │           │           │
    HIGH         │  WARNING  │   READY   │
                 │ (Low Trust│  (Ideal)  │
PERSONAL-        ├───────────┼───────────┤
IZATION          │           │           │
    LOW          │   LOW /   │ TRUSTED   │
                 │   AVOID   │ (Low Fit) │
                 └───────────┴───────────┘
```

---

## 🧪 2. Reproducible Backend Demo Scenarios

All 5 demonstration scenarios consume real backend endpoints (`POST /rank`) using valid existing student IDs (`STU_001`, `STU_002`, `STU_003`) and valid content IDs (`CNT_002`, `CNT_008`, `CNT_009`, `CNT_005`).

| Scenario Preset | Target Student | Content & Claims Evaluated | Resulting Decision State | Key Demonstration Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **Recommended — High Fit + High Trust** | `STU_001` (Aarav Sharma) | `CNT_002` (Stacks: LIFO claim)<br>`CNT_008` (Queues: FIFO claim) | **`READY`** | Demonstrates top recommendation priority when both pedagogical fit and factual trust are high. |
| **Contradiction Warning** | `STU_001` (Aarav Sharma) | `CNT_002` (Stacks: *"FIFO order"* claim - Contradicted)<br>`CNT_008` (Queues: FIFO claim) | **`CONTRADICTION_WARNING`** | Demonstrates the hard safety gate penalty (`-0.80`). High personalization CANNOT override factual contradiction. |
| **High Fit + Low Trust** | `STU_001` (Aarav Sharma) | `CNT_002` (Stacks: *"Quantum arrays"* claim - Unverified)<br>`CNT_008` (Queues: FIFO claim) | **`PERSONALIZED_LOW_TRUST`** | Demonstrates reliability concern penalty (`-0.25`). High student suitability cannot "buy back" low trust. |
| **Pedagogical Mismatch** | `STU_003` (Rohan Gupta) | `CNT_009` (Arrays: Contiguous memory claim) | **`TRUSTED_LOW_PERSONALIZATION`** | Demonstrates reliable content ($98.5/100$) that is not recommended as top choice because student has already mastered topic. |
| **Claim Verification Unavailable** | `STU_001` (Aarav Sharma) | `CNT_005` (Binary Search: No explicit claims) | **`CLAIM_DATA_UNAVAILABLE`** | Demonstrates uncertainty penalty (`-0.15`). TrustLearn does NOT assume missing claim evidence is trustworthy. |

---

## ⚔️ 3. Side-by-Side Controlled Candidate Comparison

The `ControlledComparison` UI component allows jury members to select any two candidate resources returned by `/rank` and compare them side-by-side:
- Compares Personalization Score %, TrustScore, Integration State, Safety Penalty, and Final Ranking Score.
- Displays explicit comparative ranking insights (e.g., *"Resource CNT_008 outranked Resource CNT_002 because CNT_002 incurred a -0.80 safety penalty due to factual contradiction, proving high personalization cannot override factual unreliability"*).
- Includes the **"Why TrustLearn checks both"** educational banner.

---

## 🔄 4. Demo Reset Functionality

The dashboard includes a prominent **`🔄 Reset Demo`** toolbar button. When clicked:
1. Restores student to default `STU_001` (Aarav Sharma).
2. Restores scenario preset to `standard-recommendations`.
3. Switches active view tab to `📋 Ranked Recommendations`.
4. Reloads live backend `/rank` response.

---

## 🛡️ 5. Honest AI & Anti-Leakage Compliance

- **Zero Fake AI:** No LLM API calls, no fake sources, no fabricated citations, and no frontend-only score overrides.
- **Zero Backend Algorithm Changes:** Core algorithms in `backend/services/` were unmodified.
- **Test Baseline Maintained:** All **94 backend tests** pass cleanly.
