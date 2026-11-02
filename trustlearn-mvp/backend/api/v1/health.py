"""Official GET /api/v1/health API endpoint."""

from fastapi import APIRouter
from backend.schemas.api_v1 import HealthResponseV1

router = APIRouter(tags=["Health V1"])


@router.get("/health", response_model=HealthResponseV1)
def get_health_v1() -> HealthResponseV1:
    """Official GET /api/v1/health endpoint returning system status."""
    return HealthResponseV1(
        status="healthy",
        service="trustlearn-backend",
        version="0.7.0"
    )
