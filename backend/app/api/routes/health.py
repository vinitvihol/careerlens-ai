from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.health import HealthResponse
from app.services.health_service import get_health_status

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check API health",
    description="Returns the operational status, version, and timestamp of the CareerLens AI backend.",
)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return live backend health information."""
    return get_health_status(settings)
