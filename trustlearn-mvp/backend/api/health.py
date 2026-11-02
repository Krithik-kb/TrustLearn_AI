"""Health check and status API routes."""

from fastapi import APIRouter
from typing import Dict

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=Dict[str, str])
def get_health_status() -> Dict[str, str]:
    """Exposes basic health and status response for the backend service."""
    return {
        "status": "healthy",
        "service": "trustlearn-backend",
        "version": "0.1.0"
    }
