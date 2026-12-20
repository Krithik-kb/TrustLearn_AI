"""TrustLearn MVP Backend Entry Point."""

from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from typing import AsyncIterator, Dict
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from backend.db.seed import ensure_database_seeded
from backend.api.health import router as health_router
from backend.api.personalization import router as personalization_router
from backend.api.verification import router as verification_router
from backend.api.trustscore import router as trustscore_router
from backend.api.integration import router as integration_router
from backend.api.ranking import router as ranking_router

# Official V1 Routers
from backend.api.v1.recommend import router as recommend_v1_router
from backend.api.v1.students import router as students_v1_router
from backend.api.v1.content import router as content_v1_router
from backend.api.v1.auth import router as auth_v1_router
from backend.api.v1.health import router as health_v1_router
from backend.api.v1.topics import router as topics_v1_router
from backend.api.v1.tutor import router as tutor_v1_router
from backend.api.v1.verify import router as verify_v1_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize and seed SQLite persistence on application startup."""
    ensure_database_seeded()
    yield


def is_docs_enabled() -> bool:
    """Enable Swagger/ReDoc/OpenAPI by default for local dev; disable in prod via TRUSTLEARN_ENABLE_DOCS=false."""
    return os.getenv("TRUSTLEARN_ENABLE_DOCS", "true").strip().lower() in {"1", "true", "yes"}


_DOCS_ENABLED = is_docs_enabled()

app = FastAPI(
    title="TrustLearn MVP Backend",
    description="Trust-aware personalized learning recommendation system (Ranking Engine Milestone)",
    version="0.7.0",
    lifespan=lifespan,
    docs_url="/docs" if _DOCS_ENABLED else None,
    redoc_url="/redoc" if _DOCS_ENABLED else None,
    openapi_url="/openapi.json" if _DOCS_ENABLED else None,
)

# Enable CORS for explicit frontend origins (required for secure HttpOnly credentials)
_raw_cors_origins = os.getenv("TRUSTLEARN_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
_cors_origins = [o.strip() for o in _raw_cors_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_raw_allowed_hosts = os.getenv("TRUSTLEARN_ALLOWED_HOSTS", "").strip()
if _raw_allowed_hosts:
    _allowed_hosts = [h.strip() for h in _raw_allowed_hosts.split(",") if h.strip()]
    if _allowed_hosts:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=_allowed_hosts)

# Include Legacy / Internal API Routers
app.include_router(health_router)
app.include_router(personalization_router)
app.include_router(verification_router)
app.include_router(trustscore_router)
app.include_router(integration_router)
app.include_router(ranking_router)

# Include Official AMYPO API v1 Routers
app.include_router(recommend_v1_router, prefix="/api/v1")
app.include_router(students_v1_router, prefix="/api/v1")
app.include_router(content_v1_router, prefix="/api/v1")
app.include_router(auth_v1_router, prefix="/api/v1")
app.include_router(health_v1_router, prefix="/api/v1")
app.include_router(topics_v1_router, prefix="/api/v1")
app.include_router(tutor_v1_router, prefix="/api/v1")
app.include_router(verify_v1_router, prefix="/api/v1")


@app.get("/", response_model=Dict[str, str])
def root() -> Dict[str, str]:
    """Root endpoint exposing system identity and status."""
    return {
        "message": "Welcome to TrustLearn MVP API",
        "status": "online",
        "docs_url": "/docs" if _DOCS_ENABLED else "disabled",
    }


if __name__ == "__main__":
    import os
    import uvicorn
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("backend.main:app", host=host, port=port, reload=True)




