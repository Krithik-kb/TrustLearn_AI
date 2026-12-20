# TrustLearn Verification Engine Specification & Benchmark Evaluation (PS-2)

This document specifies the design, similarity methods, classification rules, API specifications, and benchmark evaluation results for the **AI Hallucination Detection & Verification Baseline Engine (PS-2)** in TrustLearn MVP.

---

## 🛡️ Baseline Scope & Anti-Data-Leakage Declaration

The PS-2 Verification Engine is an explainable, evidence-grounded claim verification baseline. It evaluates whether input statements are supported or contradicted by reference evidence in `datasets/evidence.csv`.

> [!IMPORTANT]
> **Anti-Data-Leakage Guarantee:** The production verification engine (`VerificationService`) retrieves evidence strictly from `datasets/evidence.csv`. It **DOES NOT** load, access, or reference `datasets/verification_benchmark.csv` or `expected_label`. Ground-truth benchmark labels exist exclusively in test/evaluation code (`tests/test_verification.py`).

---

## 🔄 Verification Pipeline

```text
Claim (+ Optional Topic ID)
    │
    ▼
1. Claim Normalization (Lowercase, whitespace, punctuation)
    │
    ▼
2. Lexical & Phrase Evidence Retrieval (evidence.csv)
    │
    ▼
3. Evidence Relevance & Contradiction Signal Scoring
    │
    ▼
4. Classification Rules (SUPPORTED, CONTRADICTED, PARTIALLY_SUPPORTED, INSUFFICIENT_EVIDENCE)
    │
    ▼
5. Deterministic Human-Readable Explanation Generation
    │
    ▼
Structured Verification Response
```

---

## 🧮 Evidence Signals & Verification Labels

The verification service computes three distinct signals (separate from the future TrustScore):

- **`evidence_relevance_score`**: Lexical & n-gram similarity between claim and retrieved evidence `[0.0 - 1.0]`.
- **`support_score`**: Degree of affirmative conceptual agreement `[0.0 - 1.0]`.
- **`contradiction_score`**: Degree of opposing technical term mismatch or explicit semantic negation `[0.0 - 1.0]`.

### Classification Rules

1. **`SUPPORTED`**:
   - `evidence_relevance_score >= 0.25`
   - `support_score >= 0.30`
   - `contradiction_score < 0.25`
   - No un-established scope or partial qualifiers.

2. **`CONTRADICTED`**:
   - `evidence_relevance_score >= 0.25`
   - `contradiction_score >= 0.40` (or `contradiction_score > support_score` and `contradiction_score >= 0.25`).

3. **`PARTIALLY_SUPPORTED`**:
   - `evidence_relevance_score >= 0.25`
   - `support_score >= 0.25`
   - Claim contains absolute or universal qualifiers (e.g., "guarantee O(1)", "all circumstances", "without exception", "always uses") where reference evidence supports the core concept but specifies conditional constraints or average-case bounds.

4. **`INSUFFICIENT_EVIDENCE`**:
   - `evidence_relevance_score < 0.25`
   - No evidence records in `evidence.csv` contain sufficient information to establish or refute the claim.

---

## 📡 API Specification

### Endpoint: `POST /verify`

#### Request Body
```json
{
  "claim": "A stack operates on a Last-In-First-Out (LIFO) order.",
  "topic_id": "TOPIC_007"
}
```

#### Response Output (`200 OK`)
```json
{
  "claim": "A stack operates on a Last-In-First-Out (LIFO) order.",
  "predicted_label": "SUPPORTED",
  "evidence": [
    {
      "evidence_id": "EVD_003",
      "topic_id": "TOPIC_007",
      "claim": "A stack operates on a Last-In-First-Out (LIFO) order.",
      "evidence_text": "A stack is an abstract data type that serves as a collection of elements, with two main operations: push, which adds an element, and pop, which removes the most recently added element that was not yet removed (LIFO).",
      "source_name": "Wikipedia - Stack (abstract data type)",
      "source_url": "https://en.wikipedia.org/wiki/Stack_(abstract_data_type)",
      "source_type": "encyclopedia",
      "source_authority": "high",
      "relevance_score": 0.885
    }
  ],
  "signals": {
    "evidence_relevance_score": 0.885,
    "support_score": 0.885,
    "contradiction_score": 0.0,
    "evidence_count": 1
  },
  "explanation": "The claim is supported by evidence EVD_003 (Wikipedia - Stack (abstract data type)). The reference evidence confirms: 'A stack is an abstract data type that serves as a collection of elements...'."
}
```

---

## 📊 Benchmark Evaluation Results

Evaluated production `VerificationService` against `datasets/verification_benchmark.csv` (30 ground-truth test cases):

- **Total Benchmark Cases:** **30**
- **Correct Predictions:** **26**
- **Incorrect Predictions:** **4**
- **Overall Accuracy:** **86.67%**

### Per-Label Evaluation Matrix

| Expected Label | Total Cases | Correctly Predicted | Accuracy |
| :--- | :--- | :--- | :--- |
| **SUPPORTED** | 12 | 12 | **100.0%** |
| **CONTRADICTED** | 8 | 4 | **50.0%** |
| **PARTIALLY_SUPPORTED** | 5 | 5 | **100.0%** |
| **INSUFFICIENT_EVIDENCE** | 5 | 5 | **100.0%** |

---

## Revision Capability & Retention

Correction revisions use a bearer-capability design, not full user authentication. A newly created revision chain receives a 256-bit random owner token. The plaintext token is returned once and held only in frontend memory for the active workflow. SQLite stores only its SHA-256 hash.

The `X-Revision-Owner-Token` header is required to retrieve, extend, or delete a chain. The HTTP POST, GET, and DELETE paths return the same authorization error for missing or invalid capabilities. The token must not be placed in URLs, browser storage, logs, or error messages.

Revision chains expire after 30 days by default. Set `TRUSTLEARN_REVISION_RETENTION_DAYS` to configure the retention period between 1 and 3650 days. Expired chain cleanup transactionally removes the chain and every associated revision, including original/revised response text and stored verification payloads.

Existing V8 revisions are not migrated with a recoverable capability token because V8 did not store one. The V9 migration creates opaque chain capability hashes for legacy rows and applies the configured retention period; legacy chain plaintext capabilities cannot be recovered. SQLite backups and external database copies remain outside application deletion guarantees.

---

## ⚠️ Known Limitations & Future Improvements

- **Lexical Overlap Limits:** Complex semantic rewrites (e.g. expressing time complexity without explicit symbols) are harder to detect without dense embeddings.
- **Future Milestone Expansion:** In subsequent milestones, a local semantic transformer or LLM-assisted verifier will be integrated and evaluated against this baseline.
