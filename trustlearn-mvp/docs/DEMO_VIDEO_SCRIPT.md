# TrustLearn MVP — Demo Video Script & Shot List (3–5 Minutes)

**Target duration:** ~4 minutes  
**Environment:** Local Docker backend (`http://127.0.0.1:8000`) + React frontend (`http://localhost:5173`)  
**Data safety rule:** Use a dedicated seeded/demo student account; do not show passwords, `.env` files, or real student PII.

---

## Shot List & Timing

| Time | Scene | On-Screen Action | Narration Key Points |
| :--- | :--- | :--- | :--- |
| `0:00–0:25` | **1. Intro & Problem** | Show title slide / Dashboard overview and `docs/architecture_diagram.pdf`. | Explain the two problems solved: AI hallucinations in study content (PS-2) and one-size-fits-all learning paths (PS-4). Emphasize offline-first, CPU-only, zero paid APIs. |
| `0:25–0:55` | **2. Secure Login & Dashboard** | Log in as a demo student. Show Home dashboard, mastery summary, streak card, and sidebar navigation. | Highlight database-backed HttpOnly session cookies, CSRF protection, PBKDF2-310k password hashing, and role-based isolation (students see only their own data). |
| `0:55–1:40` | **3. PS-4: Assessment & Real-Time Adaptation** | Open **Practice & Assessments**, answer a topic quiz, submit, and show updated mastery + **My Progress**. | Explain server-side grading (answer keys are never sent to the browser) and immediate transactional mastery update (`40% prior + 60% quiz score`). |
| `1:40–2:25` | **4. PS-4: Personalized Learning Path & Goals** | Open **Learning Path** (recommendations) and **Profile & Settings** (topic goals). Start a recommended lesson. | Show prerequisite-aware recommendations, difficulty/format fit, persisted topic goals, recommendation history, and human-readable rationales explaining *why* each item is recommended. |
| `2:25–3:20` | **5. PS-2: Hallucination Verification** | Open **Verify Content**. Run (a) a supported LIFO stack claim, then (b) a contradicted FIFO claim or claim with a fabricated citation. | Point out claim-level verdicts (`trustworthy` vs `fabricated`), flagged spans with exact offsets, evidence provenance from the 95-record corpus, citation validation, correction suggestions, and disclaimer that scores are heuristic. |
| `3:20–3:50` | **6. Integrated AI Tutor** | Open the floating **AI Assistant**, ask a topic question, and inspect its verification report. | Explain that generated tutor responses pass through `/api/v1/verify/pre-delivery` before display, respecting `RELEASE`/`REVIEW`/`BLOCK` safety decisions. |
| `3:50–4:20` | **7. Docker, Latency & Wrap-Up** | Show `GET http://127.0.0.1:8000/api/v1/health`, `docker ps` (`Up (healthy)`), and summary metrics slide. | Share verified metrics: 304 backend & 47 frontend tests passed; ~56 MiB RAM; PS-2 P95 98.15 ms; PS-4 P95 50.71 ms; 96.67% v1 / 100% v2 / 83.33% 72-claim challenge. Note official AMYPO held-out evaluation and public HTTPS domain remain pending external inputs. |

---

## Pre-Recording Checklist
- [ ] Container `trustlearn-mvp-backend` is running and healthy (`docker ps`).
- [ ] Frontend dev server is running (`http://localhost:5173`).
- [ ] Browser zoom at `100%` (1080p clean desktop window, no bookmarks bar or personal tabs).
- [ ] Demo account logged in cleanly; DevTools closed during recording.
- [ ] Audio clear, steady pace; record final take as MP4 (`1080p`).
