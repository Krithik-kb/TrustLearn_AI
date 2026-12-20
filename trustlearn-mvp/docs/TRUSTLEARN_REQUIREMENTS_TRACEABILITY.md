# TrustLearn Requirements Traceability Matrix

**Audit scope:** `trustlearn-mvp` only  
**Audit date:** 2026-12-20  
**Repository state:** `main` branch, no branch change. Existing worktree changes were preserved; this audit did not stage, unstage, reset, stash, clean, or modify the SQLite database.

## 1. Audit Method

This matrix was built from repository evidence, not from prior handover claims. A row is:

- **VERIFIED COMPLETE** only when implementation and concrete tests/evaluation evidence are present.
- **PARTIALLY COMPLETE** when meaningful implementation exists but a requirement has gaps or limited evidence.
- **NOT IMPLEMENTED** when no implementation evidence was found.
- **BLOCKED BY MISSING EXTERNAL DATA** when the repository lacks required official AMYPO, human, or external data.
- **NOT YET VERIFIED** when implementation exists but live, production, or end-to-end verification is absent.

Primary evidence:

- Backend routes: `backend/main.py`, `backend/api/v1/*.py`, `backend/api/*.py`
- Services: `backend/services/*.py`
- Persistence/auth: `backend/db/*.py`, `backend/auth/*.py`
- Frontend: `frontend/src/App.tsx`, `frontend/src/components/*.tsx`, `frontend/src/services/api.ts`
- Tests: `tests/test_*.py`, `frontend/src/components/__tests__/*.test.tsx`
- Evaluation: `scripts/eval_ps2.py`, `scripts/eval_ps4.py`, `scripts/eval_p3_generalisation.py`, `reports/*.json/md`
- Deployment: `Dockerfile`, `docker-compose.yml`, `docker-compose.prod.yml`, `deploy/Caddyfile`, `docs/PRODUCTION_DEPLOYMENT.md`

Official source PDFs named in the handover (`PS2_Hallucination_Detection.pdf`, `PS4_Personalized_Learning.pdf`) were not present anywhere in the workspace at audit time. Their requirements are recorded from the supplied handover text and README/documents, and explicit PDF traceability remains blocked pending the original PDFs.

## 2. PS-2 Compliance Matrix

| Official requirement | Status | Implementation evidence | Verification evidence / gaps |
|---|---|---|---|
| AI response analysis | VERIFIED COMPLETE | `response_analyzer.py`; `ps2_analysis_service.py`; `POST /api/v1/verify` in `backend/api/v1/verify.py` | `tests/test_response_analyzer.py`, `tests/test_verify_v1.py`, `tests/test_e2e_phase1.py` |
| Reliability + probability-based hallucination estimation | VERIFIED COMPLETE | `trustscore_service.py`; `ps2_analysis_service.py` | `tests/test_trustscore.py`, `tests/test_verification_quality.py`; probability is explicitly heuristic, not calibrated (`docs/EVALUATION.md`) |
| Confidence assessment | VERIFIED COMPLETE | `VerifyResponseV1` and confidence fields in `backend/schemas/api_v1.py`; confidence calculation in `ps2_analysis_service.py` | `tests/test_verify_v1.py`, `tests/test_verification_quality.py` |
| Factual consistency + semantic correctness assessment | PARTIALLY COMPLETE | Lexical/entity evidence retrieval and clause verification in `evidence_retriever.py` and `clause_verifier.py` | Local benchmarks pass; no independent semantic/NLI corpus or official held-out dataset |
| Trustworthy / partially reliable / misleading / fabricated / unverifiable classes | VERIFIED COMPLETE | Verdict derivation in `ps2_analysis_service.py` (`trustworthy`, `partially_reliable`, `misleading`, `fabricated`, `unverifiable`) | `tests/test_verification_quality.py`, `tests/test_verify_v1.py`, independent challenge fixture |
| Claim-level supported / contradicted / partially supported / unsupported status | VERIFIED COMPLETE | Claim clauses and labels in `clause_verifier.py`; response spans in `response_analyzer.py` | `tests/test_clause_verifier.py`, `tests/test_evidence_retriever.py`, `tests/test_p2_verification_enhancements.py` |
| Contradiction detection | VERIFIED COMPLETE | `internal_contradiction_service.py`; contradiction logic in `clause_verifier.py` | `tests/test_verification_revision.py`, `tests/test_p2_verification_enhancements.py`, P3 edge-case suite |
| Trusted evidence + source verification | PARTIALLY COMPLETE | Evidence retrieval in `evidence_retriever.py`; URL/document verification in `url_verification_service.py` and `document_extraction_service.py` | Runtime evidence exists, but evidence corpus is limited and official source-verification evaluation is absent |
| Incorrect/fabricated citations/references | VERIFIED COMPLETE | `citation_validator.py`; citation findings in `ps2_analysis_service.py` | `tests/test_url_verification.py`, `tests/test_document_verification.py`, `tests/test_p2_verification_enhancements.py` |
| Facts / assumptions / opinions / generated inference distinction | PARTIALLY COMPLETE | Claim-span and structured-fact logic exists in `clause_verifier.py` and `response_analyzer.py` | Tests cover claim types partially; no complete independent type-classification evaluation |
| Explainable flagged spans with reasons | VERIFIED COMPLETE | Character offsets and reasons in `response_analyzer.py`, `ps2_analysis_service.py`, API schemas | `tests/test_response_analyzer.py`, `tests/test_verify_v1.py`, `frontend/src/components/VerifyClaimView.tsx` |
| Source credibility + supporting evidence | VERIFIED COMPLETE | Evidence and source-credibility fields in PS-2 response service and schemas | `tests/test_evidence_retriever.py`, `tests/test_verification_quality.py`; credibility is heuristic unless source metadata supports it |
| Correction recommendations | VERIFIED COMPLETE | Correction and reason-generation fields in `ps2_analysis_service.py` | `tests/test_verify_v1.py`, `tests/test_verification_quality.py`, frontend explainability tests |
| Comprehensive verification report | VERIFIED COMPLETE | `VerifyResponseV1`, document and URL report models | `backend/schemas/api_v1.py`, `tests/test_verify_v1.py`, `tests/test_document_verification.py` |
| Explainability dashboard | VERIFIED COMPLETE | `VerifyClaimView.tsx`, `ExplainabilityPanel.tsx`, live API integration | `frontend/src/components/__tests__/VerifyClaimView.test.tsx`, `ExplainabilityPanel.test.tsx`, `StitchIntegration.test.tsx` |
| `POST /api/v1/verify` | VERIFIED COMPLETE | `backend/api/v1/verify.py` | `tests/test_api_v1.py`, `tests/test_verify_v1.py`, `tests/test_auth_rbac.py` |
| `GET /api/v1/health` | VERIFIED COMPLETE | `backend/api/v1/health.py`; included in `backend/main.py` | `tests/test_health.py`, Docker healthchecks |
| Analysis latency below 10 seconds | NOT YET VERIFIED | PS-2 service and no heavyweight model | Local reports include latency, but full container and official-host p95 validation is absent |
| Fixed benchmark preservation + reproducible evaluation | VERIFIED COMPLETE | Frozen benchmark/evaluation scripts and P3 fixture integrity controls | `tests/data/independent_challenge_dataset.json`, `tests/test_p3_generalisation.py`, `.gitattributes`, `docs/EVALUATION.md` |
| Detection accuracy 45% weight | PARTIALLY COMPLETE | Local/P3 evaluation harnesses exist | `reports/ps2_evaluation.json/md`, `reports/p3_evaluation.json/md`; not official hidden-data evaluation |
| Explainability quality 25% weight | PARTIALLY COMPLETE | Flagged spans, reasons, corrections and dashboard exist | Human/independent explainability rubric not present |
| False-positive rate 15% weight | PARTIALLY COMPLETE | Benchmark FPR is measured | Official independent FPR evidence remains incomplete |
| Engineering quality 15% weight | PARTIALLY COMPLETE | FastAPI, SQLite, tests, Docker, auth | Live production security/performance validation and submission artifacts remain incomplete |

## 3. PS-4 Compliance Matrix

| Official requirement | Status | Implementation evidence | Verification evidence / gaps |
|---|---|---|---|
| Data ingestion/preprocessing | VERIFIED COMPLETE | CSV loading and SQLite seeding in `dataset_loader.py`, `db/seed.py`, `scratch/generate_datasets.py` | `tests/test_datasets.py`, `tests/test_sqlite_persistence.py` |
| Student profiles + topic mastery | VERIFIED COMPLETE | `students` and `student_topic_performance` tables; mastery endpoint | `tests/test_personalization.py`, `tests/test_api_v1.py`, `tests/test_auth_rbac.py` |
| Past quiz/assignment performance | VERIFIED COMPLETE | Assessment tables and assessment submission APIs | `tests/test_server_graded_assessments.py`, `tests/test_progress_and_engagement.py` |
| Engagement patterns/time spent | VERIFIED COMPLETE | Engagement event and progress persistence | `tests/test_progress_and_engagement.py`, `tests/test_learning_streak.py`, `frontend/src/components/__tests__/LearningProgressIntegration.test.tsx` |
| Content difficulty/duration/topic/format metadata | VERIFIED COMPLETE | `learning_content` schema; seeded catalog fields | `tests/test_datasets.py`, `tests/test_content_representation.py` |
| Local content representation/embedding | VERIFIED COMPLETE | Deterministic local representation service | `docs/CONTENT_REPRESENTATION.md`, `tests/test_content_representation.py` |
| Personalized recommendation ranking | VERIFIED COMPLETE | `personalization_service.py`, `ranking_service.py`, `POST /api/v1/recommend` | `tests/test_personalization.py`, `tests/test_ranking.py`, `reports/ps4_evaluation.md` |
| Adaptive paths/prerequisite/curriculum graph | VERIFIED COMPLETE | `curriculum_path_service.py` and topic prerequisite fields | `tests/test_p3_generalisation.py`, `tests/test_phase1_stabilisation.py` |
| Initial assessment/goal setting | PARTIALLY COMPLETE | Assessment submission and server-grading exist; persisted topic goals are now available through `PUT/GET /api/v1/students/{student_id}/goals` | `tests/test_p0_unseen_dataset_readiness.py`; frontend goal-entry workflow and goal completion automation remain to be verified |
| Foundational knowledge-gap detection | VERIFIED COMPLETE | Weakness, developing, and mastered topic classification | `tests/test_personalization.py`, `tests/test_ranking.py` |
| Reinforcement for struggling learners | VERIFIED COMPLETE | Weakness-alignment ranking and adaptive path logic | `tests/test_p3_generalisation.py`, `tests/test_personalization.py` |
| Acceleration for mastery | VERIFIED COMPLETE | Mastery-aware progression in personalization/curriculum services | `tests/test_p3_generalisation.py`, `tests/test_personalization.py` |
| Real-time activity adaptation | VERIFIED COMPLETE | Engagement/progress/assessment APIs update ranking inputs | `tests/test_progress_and_engagement.py`, `tests/test_p3_generalisation.py` |
| Human-readable reason for every recommendation | VERIFIED COMPLETE | Ranking rationale fields and frontend explainability cards | `tests/test_ranking.py`, `frontend/src/components/__tests__/ExplainabilityPanel.test.tsx`, `frontend/src/components/__tests__/RecommendationsView.test.tsx` |
| `POST /api/v1/recommend` | VERIFIED COMPLETE | `backend/api/v1/recommend.py` | `tests/test_api_v1.py`, `tests/test_auth_rbac.py` |
| `GET /api/v1/students/{student_id}/mastery` | VERIFIED COMPLETE | `backend/api/v1/students.py` | `tests/test_api_v1.py`, `tests/test_auth_rbac.py` |
| `GET /api/v1/health` | VERIFIED COMPLETE | Shared v1 health route | `tests/test_health.py` |
| Local self-hosted engine | VERIFIED COMPLETE | FastAPI/SQLite/local deterministic services | No paid/external model dependency |
| CPU-only, <=4 GB RAM | VERIFIED COMPLETE | No GPU dependency; Docker 2 GB ceiling | Local host measurements in `reports/ps4_evaluation.md`; live Docker resource verification blocked by Docker availability |
| P95 recommendation latency below 1 second | NOT YET VERIFIED | Local benchmark harness | `reports/ps4_evaluation.md` p95 23.46 ms local; containerized/official-host p95 absent |
| Single-command container startup | NOT YET VERIFIED | `docker-compose.yml` and `docker-compose.prod.yml` | Static deployment tests exist; live Docker start not executed on this host |
| No PII transmitted outside local environment | VERIFIED COMPLETE | No cloud clients; local datasets and database | Privacy implementation should be retained; network/log redaction remains a production verification item |
| Automated IR metrics 40% weight | PARTIALLY COMPLETE | Development P@5, R@5, NDCG@10 evaluation; optional independent labels now supported through `independent_relevance_labels.csv`, `relevance_labels.csv`, or `held_out_relevance.csv` | Current repository metrics remain development-only; independent held-out labels are absent |
| Human judge panel 30% weight | BLOCKED BY MISSING EXTERNAL DATA | Frontend/reporting supports explainability | No 3-mentor, 20-set judgment data or signed rubric |
| Engagement replay 20% weight | BLOCKED BY MISSING EXTERNAL DATA | Replay framework and three policies exist | Genuine `engagement_logs.csv`, AMYPO/student interactions absent |
| Engineering quality 10% weight | PARTIALLY COMPLETE | Tests, persistence, Docker, auth, OpenAPI route docs | Live security/prod validation, final submission package incomplete |

## 4. Additional Integrated Product Matrix

| Requirement | Status | Evidence | Gap / criterion |
|---|---|---|---|
| Integrated PS-2/PS-4 application | VERIFIED COMPLETE | `integration_service.py`, `ranking_service.py`, frontend API calls | Keep end-to-end ranking/verify workflows live; do not replace with static mockups |
| Actual APIs/persisted data | VERIFIED COMPLETE | React API service; SQLite repositories; no broad mock catalog at runtime | Synthetic/demo indicators must remain clearly labeled |
| Existing backend/frontend integration preserved | VERIFIED COMPLETE | `frontend/src/services/api.ts`, `App.tsx`, backend routes | Regressions: frontend 45 tests reported, plus backend suites; rerun after any change |
| SQLite persistence/migrations | VERIFIED COMPLETE | Versioned schema V1+ in `backend/db/schema.py` | Migration tests and backup/restore scripts exist; live restore test pending |
| Learning progress/engagement persistence | VERIFIED COMPLETE | Progress and engagement repositories/schema | Cross-account stale-state protections require final frontend rerun |
| Loading/empty/offline/error/retry states | PARTIALLY COMPLETE | `LoadingState.tsx`, `ErrorState.tsx`, frontend state branches | Final UX audit across all views needed |

## 5. Authentication and Security Matrix

| Requirement | Status | Evidence | Gap / criterion |
|---|---|---|---|
| Login/logout | VERIFIED COMPLETE | `/api/v1/auth/login`, `/logout`; `auth/repository.py` | Session restore/revoke tests present |
| Database-backed sessions | VERIFIED COMPLETE | `user_sessions` table and repository | Live expiry cleanup and invalidation remain operational checks |
| Password hashing | VERIFIED COMPLETE | PBKDF2 implementation in `auth/security.py` | 310k iterations is test/evidence-backed |
| HttpOnly cookie | VERIFIED COMPLETE | Login `set_cookie(httponly=True)` | Secure cookie depends on production environment |
| CSRF protection | VERIFIED COMPLETE | `require_csrf`, `X-CSRF-Token` | Preserve on every state change |
| Student/admin roles | VERIFIED COMPLETE | Role constraints and `require_admin`/`enforce_student_access` | Admin endpoint audit must remain complete |
| Student account binding | VERIFIED COMPLETE | Students bound in users table and auth service | `tests/test_auth_rbac.py` |
| Admin student directory | VERIFIED COMPLETE | `GET /api/v1/students` and `AdminStudentsView.tsx` | Verified in auth/frontend tests |
| Cross-student isolation | VERIFIED COMPLETE | `enforce_student_access` in protected routes | Legacy route audit: `/rank`, `/recommendations/{id}`, `/integrate`, `/personalize`; test suite needs all cases |
| Authorization for `/rank` | VERIFIED COMPLETE | `backend/api/ranking.py` uses `require_csrf` and `enforce_student_access` | Add/retain explicit cross-student test |
| Authorization for `/recommendations/{student_id}` | VERIFIED COMPLETE | `backend/api/personalization.py` uses session and access checks | Add/retain explicit cross-student test |
| Authorization for `/integrate` | VERIFIED COMPLETE | `backend/api/integration.py` uses access checks | Add/retain explicit cross-student test |
| Strict CORS | PARTIALLY COMPLETE | Explicit allow-origin configuration | Fail closed with no wildcard; production domains must be verified |
| HTTPS/secure production cookies | NOT YET VERIFIED | Caddy TLS and secure cookie config | Requires real domain and live Docker host |
| Secrets management | NOT YET VERIFIED | `.env.production.example`, no committed populated `.env` | Production secret values and rotation procedure need live validation |
| Rate limiting/login abuse | VERIFIED COMPLETE | Login and verification limiters; tests/docs | In-memory limiters do not scale to multi-worker deployments; keep one worker |
| Full RBAC endpoint audit | PARTIALLY COMPLETE | Core routes protected | Verify every legacy/public route and generated router against intended role policy |
| Session lifecycle/invalidation | PARTIALLY COMPLETE | Create, expire, revoke | Production session cleanup/monitoring and concurrent logout behavior need operational verification |
| Database backup/restore testing | NOT YET VERIFIED | `backup_db.py`, `restore_db.py`, Docker docs | Scripts exist but live SQLite backup/restore was not possible in this environment |
| Logging/monitoring | NOT YET VERIFIED | Basic application logging | No documented metrics/traces/alerting stack |
| Data retention/privacy | PARTIALLY COMPLETE | Local data design and no external APIs | Formal retention, deletion, and privacy procedure is incomplete |

## 6. Frontend and Integration Matrix

| Requirement | Status | Evidence | Gap / criterion |
|---|---|---|---|
| Professional responsive SaaS/EdTech UI | VERIFIED COMPLETE | React dashboard components and Stitch integration tests | Preserve live data rather than replacing components |
| Sidebar/top navigation | VERIFIED COMPLETE | `Sidebar.tsx`, `TopBar.tsx`, `App.tsx` | Responsive state behavior verify in browser |
| Cards/charts/progress visualizations | VERIFIED COMPLETE | Performance, radar, trend, subject cards | Real API-backed values |
| Warm beige/light-blue palette | PARTIALLY COMPLETE | Existing frontend tokens and `StitchIntegration.test.tsx` | Full UI audit against supplied `stitch-reference/dashboard.html` design |
| Subtle 3D/polished styling | PARTIALLY COMPLETE | Existing CSS/Tailwind-style components | Browser visual validation may be needed |
| Vertical scrolling/responsiveness | NOT YET VERIFIED | Dashboard shell and responsive classes | Browser/screenshot verification |
| Floating chatbot | VERIFIED COMPLETE | `FloatingAssistant.tsx`, tutor APIs | Student-bound history and stale-state tests |
| Correct account switching | VERIFIED COMPLETE | Request IDs and reset logic in `App.tsx` | `AuthIntegration.test.tsx`, stale response tests |
| Student-specific views | VERIFIED COMPLETE | Active student ID bound in `App.tsx` | Admin inspection and account isolation tests |

## 7. Evaluation and Benchmark Matrix

| Item | Status | Evidence | Honest interpretation |
|---|---|---|---|
| 30-case PS-2 benchmark | VERIFIED COMPLETE | `datasets/verification_benchmark.csv`, `scripts/eval_ps2.py`, `reports/ps2_evaluation.*` | Development benchmark only |
| Independent 72-claim challenge | VERIFIED COMPLETE | `tests/data/independent_challenge_dataset.json`, P3 harness/report | Preserved; report records 83.33%/macro F1 0.8148 in the handover, while the repository's older `p3_evaluation.md` reports 75.00%. Do not overwrite historical reports; run P3 v2 logic and reconcile evidence explicitly. |
| Contradiction detection evaluation | PARTIALLY COMPLETE | P3 edge-case and independent challenge evidence | Independent contradiction corpus expansion needed |
| Gold PS-2 span labels | BLOCKED BY MISSING EXTERNAL DATA | No gold character-span annotations in benchmark | Need independent gold spans before precision/recall |
| Evidence corpus expansion | PARTIALLY COMPLETE | `datasets/evidence.csv` contains a 95-record topic-covering corpus. `tests/test_datasets.py` validates provenance fields, source flags, URLs, access dates and duplicate text. `tests/test_evidence_retriever.py` validates paraphrased retrieval for the newly added concepts. | The corpus is stronger for the current 12-topic curriculum, but remains a repository-curated corpus; independent source-verification and gold-span/NLI baselines remain incomplete |
| Independent PS-2 evaluation | PARTIALLY COMPLETE | Independent challenge fixture exists | Labels and independent protocol should be documented beyond existing challenge |
| PS-4 development IR metrics | VERIFIED COMPLETE | `reports/ps4_evaluation.md/json` | Diagnostics, not independent held-out validation |
| Official independent PS-4 labels | BLOCKED BY MISSING EXTERNAL DATA | AMYPO labels absent | Use only official AMYPO data |
| Three-mentor human evaluation | BLOCKED BY MISSING EXTERNAL DATA | No human-evaluation report | 20 recommendation sets, three judges, rubric |
| Genuine engagement replay | BLOCKED BY MISSING EXTERNAL DATA | Framework exists in `scripts/eval_ps4.py` | Requires official `engagement_logs.csv`; no lift claimed |
| Resource/performance testing | PARTIALLY COMPLETE | Local scripts and Docker static tests | Live containerized CPU/RAM and p95 verification pending |
| Regression/integration tests | VERIFIED COMPLETE | 108/59 backend suite and 45 frontend tests reported by handover; rerun current checkout | P3.5 figures were not present in repository reports and must be revalidated |

## 8. Deployment and Submission Checklist

| Deliverable | Status | Evidence / missing artifact |
|---|---|---|
| README setup/run instructions | VERIFIED COMPLETE | `README.md` |
| Dockerfile | VERIFIED COMPLETE | `Dockerfile` |
| Docker Compose dev/startup | VERIFIED COMPLETE (STATIC) | `docker-compose.yml`; live Docker execution unavailable |
| Docker Compose production | PARTIALLY COMPLETE | `docker-compose.prod.yml`, Caddy, env template; real domain/TLS verification pending |
| OpenAPI specification or Postman collection | PARTIALLY COMPLETE | FastAPI `/openapi.json` exists and `docs/PS2_OFFICIAL_API.md` is partial; no complete frozen submission export/collection |
| Architecture diagram | NOT IMPLEMENTED | No submission-ready architecture diagram found |
| Model/technique card | NOT IMPLEMENTED | Partial design docs exist, but no consolidated technique/card/resource-limit document |
| Evaluation reports | PARTIALLY COMPLETE | Reports exist but many are development/diagnostic; independent human/held-out evidence absent |
| 3–5 minute demo video | NOT IMPLEMENTED | No video artifact found |
| One-page final project summary | NOT IMPLEMENTED | No submission summary found |
| Database backup/restore test | NOT YET VERIFIED | Scripts/documentation exist; live test missing |

## 9. Verified Completed Work

- FastAPI/SQLite application with official v1 health, recommendation, mastery, and verification routes.
- Claim extraction, clause verification, contradictions, citations, reliability, trust classification, explainable spans and corrections.
- PS-4 profiles, mastery, assessments, engagement, local ranking, curriculum graph and adaptive paths.
- Database-backed auth, password hashing, HttpOnly sessions, CSRF, RBAC and cross-student access enforcement.
- React live-data dashboard, login, admin directory, learning, verification, recommendations and tutor workflows.
- Deterministic evaluation harnesses, preserved P3 challenge fixture, and benchmark/report leakage controls.
- Docker, Caddy, environment template, backup/restore scripts and static deployment configuration.

## 9.1 Evidence-Corpus Progress (2026-12-20)

- Original verified baseline: 86 evidence records.
- Expanded corpus: 95 evidence records.
- All 12 existing curriculum topics remain represented. New records strengthen sorting (comparison lower bounds), recursion (divide-and-conquer), dynamic programming (0/1 knapsack and longest common subsequence), graphs (Prim, Kruskal, Edmonds-Karp), hashing and heap construction.
- Added 9 externally sourced records: 4 NIST DADS, 3 CP-Algorithms, 1 OpenDSA, and 1 Python official documentation record.
- Existing synthetic records remain separate: synthetic evidence has no external URL or access date and is not counted as authoritative.
- No existing evidence record or protected benchmark fixture was modified or removed.
- The corpus has no exact duplicate claim or exact duplicate evidence text.
- Independent paraphrased retrieval validation is used separately from classifier accuracy; no verification thresholds or scoring weights were changed.
- Validation completed: 49 dataset/evidence-retriever tests passed; 59 relevant PS-2 regression tests passed; 20 evaluation/P3 generalisation tests passed.
- Paraphrased retrieval coverage: 9/9 new concepts appeared in top-3 results; 8/9 appeared as the top retrieval. The sorting lower-bound claim retrieved EVD_087 third, behind two general sorting records, so it is documented as retrieval coverage rather than top-one precision.
- Remaining corpus gap: independent gold annotations, a broader held-out evidence corpus, and formal source-by-source review outside the current 12-topic curriculum.

## 9.2 PS-4 Compatibility Progress (2026-12-20)

- Production seeding now accepts canonical filenames and common external aliases for topics, students, performance and learning-content datasets.
- Seeding reports duplicate IDs/duplicate performance pairs, missing IDs, unknown relationships, invalid prerequisites and prerequisite cycles.
- Missing or invalid performance mastery labels are derived deterministically from assessment score instead of silently using a fixed weakness label.
- Optional independent relevance labels can now be loaded from `independent_relevance_labels.csv`, `relevance_labels.csv`, or `held_out_relevance.csv`; their presence changes the harness to independent-label mode.
- Student topic goals now persist in SQLite and are exposed through authenticated goal APIs.
- Generated recommendation sets now persist and are available through an authenticated student recommendation-history API.
- Existing development PS-4 metrics remain development diagnostics. No independent relevance labels, human mentor judgments or real engagement completion logs were fabricated.
- Schema v10 migration is verified with fresh initialization and v9-to-v10 migration tests; existing students, progress and auth data remain intact.
- Goal and recommendation-history persistence is verified across database reinitialization and duplicate history writes are deduplicated.
- Goal and history endpoints enforce existing session and student-access dependencies; student isolation and admin directory behavior are covered by RBAC tests.
- Frontend integration now includes goal creation/viewing in Settings and recommendation-history retrieval/display in Learning Path.
- Independent-label evaluation mode now reports incomplete/invalid external data separately and never fills missing independent coverage with mastery-derived development labels.
- Verification: 29 focused migration/auth/evaluation tests passed; frontend 47 tests passed; frontend production build passed.
- Full backend suite: 301 tests passed after migration, persistence, auth and independent-evaluation integration verification.
- Newly measured development diagnostics: P@5 0.4286, R@5 0.6838, NDCG@10 0.9295.
- Newly measured recommendation p95: 167.52 ms; process RSS: 32.09 MB; traced heap: 0.26 MB.
- Genuine human judging and genuine engagement replay remain blocked by missing independent judge results and `engagement_logs.csv`/equivalent real completion data.

## 9.3 Security and Deployment Readiness Progress (2026-12-20)

- **VERIFIED:** Production mode fail-closes on missing domain, CORS, allowed-host, or secure-cookie configuration.
- **VERIFIED:** Wildcard CORS and HTTP production origins are rejected; production placeholder service secrets are rejected.
- **VERIFIED:** Direct API responses include content-type, frame, referrer and permissions headers; production responses also add HSTS.
- **VERIFIED:** Production Compose requires `.env` and explicit domain/CORS/allowed-host values.
- **VERIFIED:** Frontend production builds use same-origin API URLs unless `VITE_API_BASE_URL` is explicitly configured.
- **VERIFIED:** Backup utility creates integrity-checked SQLite backups and does not reuse prior timestamp filenames.
- **VERIFIED:** Restore utility removes stale WAL/SHM sidecars, verifies integrity/foreign keys, and creates an existing-target rollback copy.
- **LIMITATION:** Docker CLI is available, but the Linux Docker daemon is not running; live container startup, restart, memory and containerized latency remain unverified.
- **LIMITATION:** HTTPS/TLS cannot be proven without a public DNS name and live Caddy/ACME deployment.
- **LIMITATION:** Full production monitoring, external secret rotation, off-site backup encryption and retention automation remain operator responsibilities.
- Security hardening: production startup now validates mandatory HTTPS CORS, allowed hosts, secure cookies and domain configuration; wildcard CORS and unsafe placeholder secrets fail startup.
- Defensive API response headers are applied directly by FastAPI and additionally by Caddy.
- Production Compose requires `.env` and explicit domain/CORS/allowed-host values.
- Online backups use collision-resistant timestamps and restrictive permissions; restore creates a timestamped rollback copy before replacing an existing target.

## 10. Remaining Work and Dependencies

### Priority implementation order

1. **Resolve genuine PS-2 gaps:** expand evidence provenance/corpus and independent contradiction evidence; then assess lightweight offline NLI only after baselines.
2. **Prepare official PS-4 compatibility:** define/import AMYPO compatible official labels, engagement logs and held-out relevance data without changing existing ranking weights.
3. **Complete application integration/security audit:** verify all legacy routes, public endpoints, stale-state behavior and cross-student isolation.
4. **UI/UX browser validation:** validate responsive layout, scrolling, loading/error/empty states and palette against `stitch-reference/dashboard.html`.
5. **Security/production hardening:** live TLS, domain/CORS/host, secret, backup/restore, monitoring and retention verification.
6. **Independent evaluation and performance:** run official or independent data where available, containerized latency/RAM tests and full regression suite.
7. **Submission package:** OpenAPI/Postman export, architecture diagram, technique card, evaluation reports, demo video and final summary.

Dependencies:

- Evidence expansion and independent gold spans block independent PS-2 evaluation completion.
- AMYPO relevance labels and engagement logs block official IR/human/replay completion.
- Real domain/Docker host blocks HTTPS and live container verification.
- Production verification blocks final security and deployment completeness.
- UI browser verification can proceed with synthetic/demo data, but must not replace live workflows.

## 11. Blocked Items and Missing External Inputs

| Blocked item | Exact missing input |
|---|---|
| Official PDF compliance comparison | `PS2_Hallucination_Detection.pdf`, `PS4_Personalized_Learning.pdf` |
| Human PS-4 judging | 3 mentor identities/availability, 20 sampled sets, scoring rubric and completed scores |
| Engagement lift | Genuine AMYPO `engagement_logs.csv` or equivalent recorded interactions with completion outcomes |
| Independent PS-4 relevance | Independent held-out content relevance labels, not weakness-derived development labels |
| Gold-span PS-2 evaluation | Character-offset gold spans and a gold annotation protocol |
| Official hidden judging | AMYPO held-out datasets and judge execution environment |
| Live container verification | Docker-enabled host and real production domain |
| Production security verification | Real TLS/DNS, secure secret values and production logs/monitoring |

## 12. Acceptance Criteria for Completion

The project may be called complete only when all of the following are true:

1. Every PS-2/PS-4 implementation row is VERIFIED COMPLETE or explicitly BLOCKED with the exact external input.
2. End-to-end APIs use persisted, authenticated data and cross-student access isolation passes.
3. The evidence corpus and independent PS-2 evaluations are reproducible and do not leak benchmark labels into production.
4. PS-4 metrics distinguish development diagnostics from official/independent evidence; no lift is claimed without genuine logs.
5. Container startup, CPU/RAM, p95 latency and HTTPS behavior are verified on a real deployment environment.
6. Live backup/restore and security configuration checks pass.
7. README, OpenAPI/Postman export, architecture, technique card, evaluation reports, demo and final summary are complete.
8. The full regression suite passes from the final code state without altering protected benchmark fixtures or historical reports.
