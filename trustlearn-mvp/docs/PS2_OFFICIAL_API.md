# Official PS-2 Verification & Reliability API (`POST /api/v1/verify`)

## 1. Architecture Overview
The **PS-2 Verification Engine** provides evidence-grounded AI hallucination detection, reliability scoring, and claim span verification for TrustLearn MVP.

```
AI-Generated Response Text (+ optional source_context)
                        │
                        ▼
            ResponseAnalyzer Service
      (Sentence Segmentation & Offset Extraction)
                        │
                        ▼
      Extracted Claim Spans [{text, start, end}]
                        │
                        ▼
           VerificationService Engine
      (Evidence Retrieval & Contradiction Detection)
                        │
                        ▼
           TrustScore & PS-2 Aggregator
 (Reliability Score, Hallucination Risk, Verdict, Spans)
                        │
                        ▼
             POST /api/v1/verify Response
```

---

## 2. Response Analyzer & Claim Span Extraction
The [`ResponseAnalyzer`](file:///c:/Users/Asus-pc/OneDrive/Desktop/Ai_hallucination_detection_and_generation/trustlearn-mvp/backend/services/response_analyzer.py) splits arbitrary AI response paragraphs into discrete sentence/claim units:

1. **Regex Segmentation**: Uses multiline sentence boundary matching (`.`, `!`, `?`, `\n`) while tracking exact character offsets (`start`, `end`).
2. **Whitespace Normalization**: Preserves character slice indices relative to the original `response_text`.
3. **Sentence Unit Classification**: Categorizes spans into `factual_statement`, `opinion`, `assumption_inference`, or `unsupported_general`.

---

## 3. Verification & TrustScore Pipeline
Each extracted claim span is evaluated through the existing deterministic TrustLearn verification engines:

1. **Evidence Retrieval**: Queries `datasets/evidence.csv` using Jaccard unigram + bigram lexical matching + key phrase boost.
2. **Signal Calculation**: Calculates `evidence_relevance_score`, `support_score`, and `contradiction_score`.
3. **Contradiction Detection**: Evaluates opposing technical terms (e.g., LIFO vs FIFO, O(1) vs O($N^2$)) and claim negations.
4. **Claim Classification**: Assigns labels (`SUPPORTED`, `CONTRADICTED`, `PARTIALLY_SUPPORTED`, `INSUFFICIENT_EVIDENCE`).
5. **Claim-Level TrustScore**: Computes deterministic 0–100 claim trust score with a -60 point penalty for contradicted assertions.

---

## 4. Official API v1 Request / Response Contract

### `POST /api/v1/verify`

**Request Payload**:
```json
{
  "response_text": "A stack operates on a Last-In-First-Out (LIFO) order. A stack removes elements in First-In-First-Out order.",
  "source_context": "Optional reference documentation string"
}
```

**Response Payload**:
```json
{
  "reliability_score": 39.0,
  "hallucination_probability": 0.65,
  "confidence": 0.85,
  "factual_consistency": 0.35,
  "source_credibility": 1.0,
  "verdict": "misleading",
  "flagged_spans": [
    {
      "text": "A stack removes elements in First-In-First-Out order.",
      "start": 54,
      "end": 108,
      "label": "CONTRADICTED",
      "reason": "Claim is contradicted by ground-truth reference evidence from Wikipedia - Stack (abstract data type).",
      "explanation": "The claim is contradicted by evidence EVD_003 (Wikipedia - Stack (abstract data type)). While the claim asserts 'A stack removes elements in First-In-First-Out order.', the reference evidence states: 'A stack is an abstract data type... LIFO.'",
      "evidence": [
        {
          "evidence_id": "EVD_003",
          "topic_id": "TOPIC_007",
          "claim": "A stack operates on a Last-In-First-Out (LIFO) order.",
          "evidence_text": "A stack is an abstract data type that serves as a collection of elements... (LIFO).",
          "source_name": "Wikipedia - Stack (abstract data type)",
          "source_url": "https://en.wikipedia.org/wiki/Stack_(abstract_data_type)",
          "source_type": "encyclopedia",
          "source_authority": "high",
          "relevance_score": 0.72
        }
      ]
    }
  ],
  "claims_evaluated": 2,
  "issues": [
    "Factually contradicted claim detected: 'A stack removes elements in First-In-First-Out order.'"
  ],
  "correction_recommendations": [
    "Review this statement against reference evidence 'A stack is an abstract data type...' from Wikipedia - Stack (abstract data type) and correct the assertion."
  ],
  "explanation": "Evaluated 2 claim span(s). Verdict: 'misleading' (Reliability Score: 39.0/100, Estimated Hallucination Risk: 0.6500). Found 1 supported, 1 contradicted, 0 partially supported, and 0 unverifiable claim(s)."
}
```

---

## 5. Metric Methodologies

### A. Reliability Score (`reliability_score`)
- **Range**: `0.0` to `100.0` (float, 1 decimal place).
- **Calculation**: Average of claim-level TrustScores across all evaluated spans. If any claim is `CONTRADICTED`, capped at maximum `39.0`.

### B. Estimated Hallucination Risk / Probability (`hallucination_probability`)
- **Range**: `0.0` to `1.0` (float, 4 decimal places).
- **Important Disclaimer**: This metric represents a **system estimated hallucination risk score** derived transparently from claim verification outcomes; it is **NOT** a statistically calibrated probability.
- **Formula**:
  $$\text{Risk} = \frac{0.65 \times N_{\text{contradicted}} + 0.35 \times N_{\text{insufficient}} + 0.15 \times N_{\text{partially\_supported}}}{N_{\text{total}}}$$
  If $N_{\text{contradicted}} > 0$, $\text{hallucination\_probability} = \max(0.60, \text{Risk})$. If all claims are supported, $\text{hallucination\_probability} = \max(0.02, \text{Risk})$.

### C. System Confidence Estimate (`confidence`)
- **Range**: `0.0` to `1.0` (float, 4 decimal places).
- **Formula**:
  $$\text{Confidence} = 0.40 \times \text{AvgRelevance} + 0.35 \times \text{EvidenceCoverage} + 0.15 \times \text{AvgAuthority} + 0.10 \times \text{Consistency}$$

### D. Factual Consistency (`factual_consistency`)
- **Range**: `0.0` to `1.0` (float, 4 decimal places).
- **Formula**:
  $$\text{FactualConsistency} = \max\left(0.0, \frac{1.0 \times N_{\text{supported}} + 0.6 \times N_{\text{partially\_supported}} - 0.3 \times N_{\text{contradicted}}}{N_{\text{total}}}\right)$$

### E. Source Credibility (`source_credibility`)
- **Range**: `0.0` to `1.0` (float, 4 decimal places).
- **Authority Mapping**: `high` = 1.0, `medium` = 0.7, `low` = 0.4, `unknown` = 0.5. Average authority rating of retrieved evidence.

---

## 6. Verdict Mapping Matrix

| Official Verdict Enum | Trigger Condition |
| :--- | :--- |
| **`trustworthy`** | `reliability_score >= 80.0` AND $N_{\text{contradicted}} == 0$ AND `factual_consistency >= 0.80` |
| **`partially_reliable`** | `reliability_score >= 50.0` AND $N_{\text{contradicted}} == 0$ |
| **`misleading`** | `reliability_score < 55.0` OR $N_{\text{contradicted}} \ge 1$ |
| **`fabricated`** | `reliability_score < 35.0` AND ($N_{\text{contradicted}} \ge 2$ OR explicit false assertion detected) |
| **`unverifiable`** | All extracted claim spans are categorized as `INSUFFICIENT_EVIDENCE` |

---

## 7. Flagged Spans & Correction Recommendations
- Spans with label `CONTRADICTED`, `PARTIALLY_SUPPORTED`, or `INSUFFICIENT_EVIDENCE` are returned in `flagged_spans`.
- Each flagged span includes character offsets (`start`, `end`), exact `text`, `reason`, `explanation`, and `evidence`.
- Actionable `correction_recommendations` advise how to revise claims grounded in retrieved evidence text without fabricating replacement text.

---

## 8. Anti-Data-Leakage Guarantee
Production code strictly queries `datasets/evidence.csv` and DOES NOT load `datasets/verification_benchmark.csv` or `expected_label`. Ground-truth benchmark files are used solely within test evaluation suites ([test_verification.py:L151](file:///c:/Users/Asus-pc/OneDrive/Desktop/Ai_hallucination_detection_and_generation/trustlearn-mvp/tests/test_verification.py#L151)).
