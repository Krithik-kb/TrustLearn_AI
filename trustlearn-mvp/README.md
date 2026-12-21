## Local Setup & Quickstart

This section explains how to install, configure, run, and test TrustLearn MVP on a local Windows, Linux, or macOS machine.

There are two ways to run the application:

- **Option A — Docker Compose (Recommended):** Start the containerized backend with one command. Run the frontend separately using Vite.
- **Option B — Local Development:** Run the FastAPI backend and React frontend directly on your machine.

Choose one backend execution method. Do not start both methods simultaneously on port 8000.

### 1. Prerequisites

| Software | Required version | Purpose |
|---|---|---|
| Python | 3.11 or newer | Backend development |
| Node.js | 18 or newer | Frontend development |
| npm | Included with Node.js | Frontend dependencies |
| Git | Latest stable | Clone the repository |
| Docker Desktop / Docker Engine | Latest stable | Containerized execution |

Verify the installations:

**Windows PowerShell:**
```powershell
git --version
py --version
node --version
npm --version
docker --version
docker compose version
```

Docker is required only if you choose Option A.

### 2. Download the Repository

Clone the repository:

```bash
git clone https://github.com/Krithik-kb/TrustLearn_AI.git
cd TrustLearn_AI/trustlearn-mvp
```

All subsequent commands assume that the terminal is inside the `trustlearn-mvp` directory.

### 3. Option A — Run Using Docker Compose (Recommended)

Docker Compose starts the containerized FastAPI backend with its configured dependencies, environment, health check, and persistent SQLite volume.

**Step 1: Build and start the backend**

```bash
docker compose up -d --build
```

**Step 2: Verify the container**

```bash
docker compose ps
```

**Step 3: Check backend health**

Windows PowerShell:
```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Linux/macOS:
```bash
curl http://127.0.0.1:8000/api/v1/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "trustlearn-backend",
  "version": "0.7.0"
}
```

**Step 4: Start the frontend**

Open a second terminal:

```bash
cd frontend
npm ci
```

Create `frontend/.env.local` with:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

Open the application:

http://localhost:5173

The frontend communicates with the Dockerized backend through the configured API base URL.

**Useful Docker commands**

View backend logs:
```bash
docker compose logs -f
```

Stop the application:
```bash
docker compose down
```

Restart the backend:
```bash
docker compose restart
```

To preserve student data, do not use `docker compose down -v`. Removing the volume deletes the persisted SQLite database.

### 4. Option B — Run Without Docker (Local Development)

Use this method when developing or debugging the backend and frontend independently.

#### Step 1: Set up the Python backend

From the `trustlearn-mvp` directory, create a virtual environment:

**Windows PowerShell:**
```powershell
py -3.11 -m venv .venv
```

Install backend dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Start the FastAPI server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --host localhost --port 8000
```

**Linux/macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn backend.main:app --reload --host localhost --port 8000
```

The backend is now available at:

- API base URL: http://localhost:8000
- Health check: http://localhost:8000/api/v1/health
- Interactive API documentation: http://localhost:8000/docs

Keep this terminal running.

#### Step 2: Set up the React frontend

Open a second terminal.

Navigate to the frontend directory:

```bash
cd trustlearn-mvp/frontend
```

Install dependencies:

```bash
npm ci
```

Create or update `frontend/.env.local`:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the Vite development server:

```bash
npm run dev
```

Open:

http://localhost:5173

Keep both frontend and backend terminals running while using the application.

### 5. Running Tests

Run the backend test suite from the `trustlearn-mvp` directory:

```bash
python -m pytest -v
```

Run frontend tests:

```bash
cd frontend
npm test -- --run
```

Verify frontend TypeScript and production build:

```bash
npm run build
```

### 6. Running Evaluation Harnesses

Run the evaluation scripts from the `trustlearn-mvp` root directory:

**PS-2 — Hallucination Detection**
```bash
python scripts/eval_ps2.py
```

**PS-4 — Personalized Recommendation Evaluation**
```bash
python scripts/eval_ps4.py
```

**P3 — Independent Generalization Challenge**
```bash
python scripts/eval_p3_generalisation.py
```

The evaluation scripts generate diagnostic reports under `reports/`.

Do not overwrite or modify the original benchmark datasets when reproducing evaluations.

Official AMYPO held-out evaluation and engagement results remain pending until the official evaluation data is supplied.

### 7. Configuration Reference

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Frontend URL used to communicate with the backend |
| `DATASETS_DIR` | Location of backend CSV datasets |
| `TRUSTLEARN_DB_PATH` | SQLite database file location |
| `TRUSTLEARN_COOKIE_SECURE` | Enables Secure session cookies |
| `TRUSTLEARN_COOKIE_SAMESITE` | Configures session-cookie SameSite policy |
| `TRUSTLEARN_CORS_ORIGINS` | Permitted frontend origins |

Local development should use the local API URL. Production environment variables must be configured separately on the deployment platform.

### 8. Troubleshooting

**Backend does not start**
- Verify the Python version.
- Confirm backend dependencies were installed.
- Check whether port 8000 is already in use.
- Ensure the terminal is running from the `trustlearn-mvp` root directory.

**Frontend cannot connect to the backend**
- Confirm the backend health endpoint returns a healthy response.
- Check `frontend/.env.local`.
- Ensure `VITE_API_BASE_URL` points to the correct backend URL.
- Restart Vite after changing environment variables.

**Docker container fails to start**
- Confirm Docker Desktop or Docker Engine is running.
- Check container logs using `docker compose logs -f`.
- Check whether port 8000 is already occupied.

**Frontend changes are not reflected**
- Stop and restart the Vite development server.
- Rebuild the frontend if necessary.

### 9. Production Deployment

For production deployment, use the dedicated configuration and instructions in:

- `docker-compose.prod.yml`
- `deploy/Caddyfile`
- `.env.production.example`
- `docs/PRODUCTION_DEPLOYMENT.md`

Production deployment requires HTTPS, a real domain, and correctly configured environment variables.

The local development instructions above do not configure a public production deployment.