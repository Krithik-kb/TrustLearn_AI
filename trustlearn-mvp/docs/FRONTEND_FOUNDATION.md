# TrustLearn Frontend Foundation Specification (M8.1)

This document specifies the technology stack, project architecture, API client integration, demo configurations, and execution instructions for the **M8.1 Frontend Dashboard Foundation** in TrustLearn MVP.

---

## 🚀 1. Frontend Technology Stack & Rationale

- **Framework:** React 19 + TypeScript (Scaffolding via Vite 6).
- **Styling:** Vanilla CSS Custom Properties (CSS variables) for modern dark-mode aesthetic without heavy framework dependencies.
- **Build Tool:** Vite (Ultra-fast HMR and bundling).
- **HTTP Client:** Fetch API wrapped in a centralized, typed API client service (`src/services/api.ts`).

### Rationale
React + Vite provides a lightweight, modular, and hackathon-demo-friendly architecture. It directly renders backend-computed Personalization Scores, TrustScores, M6/M7 Integration States, and ranking rationale with high visual polish while preserving 100% decoupling from backend calculation logic.

---

## 📁 2. Project Directory Structure

```text
trustlearn-mvp/
├── backend/
│   └── main.py (Configured with CORSMiddleware)
│
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── main.tsx
│       ├── App.tsx (Dashboard Shell & State)
│       ├── index.css (Dark Mode CSS Design System)
│       │
│       ├── components/
│       │   ├── Header.tsx (System Identity & Health Indicator)
│       │   ├── StudentProfile.tsx (Profile Panel & Scenario Switcher)
│       │   ├── RecommendationCard.tsx (Ranked Resource Card with Claim Audit Drawer)
│       │   ├── TrustScore.tsx (0-100 Progress Bar & Status Badge)
│       │   ├── PersonalizationScore.tsx (Percentage & Sub-factor Breakdown)
│       │   ├── RecommendationState.tsx (M6/M7 State Badges)
│       │   ├── LoadingState.tsx (Spinner & Loading Feedback)
│       │   └── ErrorState.tsx (Backend Error Banner & Retry)
│       │
│       ├── services/
│       │   ├── api.ts (Typed API Integration Layer)
│       │   └── demoConfig.ts (Validated Student & Scenario Presets)
│       │
│       └── types/
│           └── api.ts (TypeScript Interfaces for Backend Schemas)
│
└── docs/
    └── FRONTEND_FOUNDATION.md
```

---

## 📡 3. API Integration Architecture & Endpoints Consumed

All API calls are centralized in `src/services/api.ts`. UI components **never** invoke `fetch()` directly.

| Endpoint | HTTP Method | Frontend Function | Description & Purpose |
| :--- | :--- | :--- | :--- |
| **`/health`** | `GET` | `checkHealth()` | Checks system status and displays `● Local AI Engine Connected` pill in Header. |
| **`/rank`** | `POST` | `fetchRankings()` | Primary endpoint fetching multi-resource candidate rankings, scores, safety penalties, and explanations. |
| **`/recommendations/{id}`** | `GET` | `fetchPersonalization()` | Prepared for direct PS-4 profile inspection in M8.2. |
| **`/integrate`** | `POST` | `fetchIntegration()` | Prepared for single-candidate integration state audits. |
| **`/trustscore`** | `POST` | `fetchTrustScore()` | Prepared for direct claim-level TrustScore analysis. |

---

## 🛠️ 4. How to Start Backend & Frontend

### Step 1: Start FastAPI Backend
From project root (`trustlearn-mvp`):
```bash
.\venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```
Backend API interactive documentation will be available at: `http://127.0.0.1:8000/docs`

### Step 2: Start Vite Frontend
In a separate terminal window, navigate to `frontend/` and run:
```bash
cd frontend
npm run dev
```
Frontend dashboard will launch locally at: `http://localhost:5173`

---

## 🧪 5. Demo Presets & Data Sourcing

The frontend uses **ONLY** valid existing dataset student identifiers (`STU_001`, `STU_002`, `STU_003`) and valid candidate content IDs (`CNT_002`, `CNT_008`, `CNT_009`, `CNT_005`). No fake scores or labels are computed or fabricated on the frontend.

| Scenario Preset | Target Student | Key Features & Tested Safety Gates |
| :--- | :--- | :--- |
| **Standard Evaluation** | `STU_001` (Aarav Sharma) | Balanced evidence claims across Stacks (`CNT_002`), Queues (`CNT_008`), and Arrays (`CNT_009`). Displays `READY` state. |
| **Safety Gate Test** | `STU_001` (Aarav Sharma) | Injects a contradicted claim into Stack content to demonstrate `CONTRADICTION_WARNING` and `-0.80` safety penalty. |
| **Reliability Concern Test** | `STU_001` (Aarav Sharma) | Injects unverified claims to trigger `PERSONALIZED_LOW_TRUST` state with `-0.25` safety penalty. |
| **Pedagogical Mismatch Test** | `STU_003` (Rohan Gupta) | Evaluates beginner Array content for a student who has mastered Arrays (`TRUSTED_LOW_PERSONALIZATION`). |

---

## 🔒 6. Backend Protection Compliance

- No scoring, verification, TrustScore, or ranking algorithms were modified.
- Minimal backend modification: Added standard `CORSMiddleware` to `backend/main.py` to allow cross-origin requests from the local frontend dev server.
- All **94 backend tests** continue to pass cleanly.

---

## 📌 7. Implemented in M8.1 vs Remaining for M8.2+

### Implemented in M8.1:
- Complete React + Vite dashboard shell and typography styling.
- Header with live `● Local AI Engine Connected` status indicator.
- Compact Student Profile panel with live student & scenario presets switcher.
- Modular visual components: `TrustScore` (progress bar + status badge), `PersonalizationScore` (percentage + factor pills), `RecommendationState` (decision badges), `RecommendationCard` (collapsible claim audit drawer).
- Typed API integration layer connected live to `POST /rank` and `GET /health`.
- Production bundle build verified with `npm run build`.

### Reserved for Later Steps (M8.2 / M9):
- Advanced trend charts and score distribution graphs.
- Interactive custom claim input box.
- Benchmark accuracy evaluation dashboard.
- Hackathon jury presentation view mode.
