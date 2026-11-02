"""TrustLearn MVP Backend Entry Point."""

from fastapi import FastAPI
from typing import Dict
from fastapi.middleware.cors import CORSMiddleware
from backend.api.health import router as health_router
from backend.api.personalization import router as personalization_router
from backend.api.verification import router as verification_router
from backend.api.trustscore import router as trustscore_router
from backend.api.integration import router as integration_router
from backend.api.ranking import router as ranking_router

# Official V1 Routers
from backend.api.v1.recommend import router as recommend_v1_router
from backend.api.v1.students import router as students_v1_router
from backend.api.v1.health import router as health_v1_router
from backend.api.v1.verify import router as verify_v1_router

app = FastAPI(
    title="TrustLearn MVP Backend",
    description="Trust-aware personalized learning recommendation system (Ranking Engine Milestone)",
    version="0.7.0"
)

# Enable CORS for local frontend connectivity
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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
app.include_router(health_v1_router, prefix="/api/v1")
app.include_router(verify_v1_router, prefix="/api/v1")


@app.get("/", response_model=Dict[str, str])
def root() -> Dict[str, str]:
    """Root endpoint exposing system identity and status."""
    return {
        "message": "Welcome to TrustLearn MVP API",
        "status": "online",
        "docs_url": "/docs"
    }


if __name__ == "__main__":
    import os
    import uvicorn
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("backend.main:app", host=host, port=port, reload=True)




