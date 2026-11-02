# Content Representation & Embedding Layer (PS-4)

## 1. Overview & Purpose
The **Content Representation Layer** satisfies the official **AMYPO PS-4 requirement** for a self-hosted, lightweight content embedding space. It transforms learning resource text metadata into sparse vector representations, enabling cosine similarity matching between active student learning topics/queries and candidate learning resources.

---

## 2. Selection Rationale: Local TF-IDF vs External Embeddings
Local **Term Frequency-Inverse Document Frequency (TF-IDF)** was selected as the core vectorization technique for the MVP based on strict non-functional constraints:

| Metric / Constraint | Local TF-IDF Vectorizer | Remote Cloud / LLM Embeddings |
| :--- | :--- | :--- |
| **Execution Environment** | 100% Local CPU | Cloud / API Key Required |
| **Inference Latency** | < 1 ms | 200 - 1500 ms (Network overhead) |
| **Memory Footprint** | < 1.0 MB RAM | > 500 MB - 4.0 GB RAM |
| **Cost / Third-party Dependencies** | $0.00 (Zero paid APIs) | Per-token API Billing |
| **Determinism** | 100% Deterministic & Reproducible | Non-deterministic / Model Drift |

---

## 3. Input Text Metadata Fields
Document representations are constructed strictly from semantically rich, ground-truth text columns present in `datasets/learning_content.csv`:

1. `title`: Concise title of the learning resource (e.g., *"Python Official Data Structures Guide - Lists & Arrays"*).
2. `description`: Analytical summary of concepts covered.
3. `learning_objective`: Intended educational outcome (e.g., *"Understand how array-like lists function in Python."*).

---

## 4. Vectorization Process
1. **Text Preprocessing & Tokenization**:
   - Converts input text to lowercase.
   - Strips non-alphanumeric punctuation.
   - Filters out 120+ standard English stopwords (e.g., *the, is, at, which, on*).
2. **Term Frequency (TF)**:
   - Computes relative frequency of term $t$ in document $d$:
     $$\text{TF}(t, d) = \frac{\text{count}(t, d)}{\sum_{t' \in d} \text{count}(t', d)}$$
3. **Smooth Inverse Document Frequency (IDF)**:
   - Evaluates inverse document frequency across $N$ catalog items:
     $$\text{IDF}(t) = \ln\left(\frac{1 + N}{1 + \text{DF}(t)}\right) + 1.0$$
4. **L2 Normalization**:
   - Computes Euclidean norm $\|V_d\|_2$ to normalize sparse document vectors.

---

## 5. Cosine Similarity Formula
Cosine similarity between a target query text vector $\mathbf{q}$ and content document vector $\mathbf{c}$ measures orientation angle independent of text length:

$$\text{CosineSimilarity}(\mathbf{q}, \mathbf{c}) = \frac{\mathbf{q} \cdot \mathbf{c}}{\|\mathbf{q}\|_2 \|\mathbf{c}\|_2} = \frac{\sum_{t \in \mathbf{q} \cap \mathbf{c}} \text{TFIDF}(t, \mathbf{q}) \times \text{TFIDF}(t, \mathbf{c})}{\|\mathbf{q}\|_2 \|\mathbf{c}\|_2}$$

Outputs are bounded in range $[0.0, 1.0]$.

---

## 6. PS-4 Integration & Pipeline Flow
The TF-IDF similarity signal integrates directly into `PersonalizationService`:

```
User Query / Active Topic Context
                │
                ▼
ContentRepresentationService.similarity(query_text, content_id)
                │
                ▼
  RecommendationFactors.semantic_similarity
                │
                ▼
Enhanced Topic Relevance & Personalization Score
```

- Exposed explicitly in `RecommendationFactors.semantic_similarity`.
- Influences `topic_relevance` when explicit `context.current_topic` values are supplied to `/api/v1/recommend`.

---

## 7. CPU Compatibility & Memory Efficiency
- **Memory Footprint**: <1 MB RAM for storing document vectors across dataset items.
- **CPU Time**: Less than 0.5 ms per vector comparison.
- **No GPU Requirements**: Operates on standard multi-core or single-core CPU environments.

---

## 8. Zero External API Guarantee
The implementation is self-contained in `backend/services/content_representation_service.py` using Python's standard library (`math`, `re`, `collections`). It makes 0 HTTP calls to OpenAI, Gemini, Hugging Face, or remote embedding endpoints.

---

## 9. Explainability & Matched Terms
To prevent black-box recommendation decisions, `get_representation_explainability()` extracts explicit matched vocabulary terms:

```json
{
  "content_id": "CNT_002",
  "title": "Wikipedia Entry: Stack (Abstract Data Type)",
  "cosine_similarity": 0.4285,
  "matched_terms": ["data", "lifo", "operation", "stack"],
  "matched_terms_count": 4
}
```

---

## 10. Known Scope Limitations
- **Exact & Stemmed Vocabulary Matching**: Relying on unigram tokenization means synonym matching (e.g., "array" vs "vector") depends on explicit vocabulary occurrence in title/description.
- **Static Catalog Index**: Index builds in-memory on service startup. Adding new catalog records requires invoking `build_index()`.

---

## 11. Official AMYPO API V1 Endpoints Introduced

### 1. `POST /api/v1/recommend`
Generates top-k personalized recommendations for a student.

**Request Payload**:
```json
{
  "student_id": "STU_001",
  "top_k": 5,
  "context": {
    "current_topic": "TOPIC_001"
  }
}
```

**Response Payload**:
```json
{
  "student_id": "STU_001",
  "generated_at": "2026-09-28T11:43:00.000000+00:00",
  "recommendations": [
    {
      "content_id": "CNT_001",
      "title": "Python Official Data Structures Guide - Lists & Arrays",
      "score": 0.8925,
      "reason": "Recommended because this article on Arrays targets an identified primary weakness..."
    }
  ]
}
```

---

### 2. `GET /api/v1/students/{student_id}/mastery`
Retrieves comprehensive student topic mastery records and categorizations.

**Response Payload**:
```json
{
  "student_id": "STU_001",
  "student_name": "Aarav Sharma",
  "programming_experience": "beginner",
  "learning_preference": "textual",
  "primary_weaknesses": ["TOPIC_002", "TOPIC_005"],
  "developing_topics": ["TOPIC_003", "TOPIC_004", "TOPIC_006", "TOPIC_007"],
  "mastered_topics": [],
  "topic_mastery": [
    {
      "topic_id": "TOPIC_002",
      "topic_name": "Strings",
      "assessment_score": 54.5,
      "mastery_level": "weakness",
      "questions_attempted": 11,
      "questions_correct": 6
    }
  ]
}
```

---

### 3. `GET /api/v1/health`
Health check endpoint returning system status and service version (`0.7.0`).
