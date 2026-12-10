from datetime import datetime, timezone

from app.core.config import Settings
from app.db.session import check_database_connection
from app.schemas.health import HealthResponse


def get_health_status(settings: Settings) -> HealthResponse:
    """Build the current API health status payload."""
    database_status = check_database_connection(settings.DATABASE_URL or "")
    return HealthResponse(
        status="ok",
        service=settings.PROJECT_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        timestamp=datetime.now(timezone.utc),
        database=database_status,
    )
