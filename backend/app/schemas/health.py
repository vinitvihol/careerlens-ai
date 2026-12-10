from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response schema for the API health check endpoint."""

    status: Literal["ok"] = Field(description="Overall API service status.")
    service: str = Field(description="Human-readable service name.")
    version: str = Field(description="Current API version.")
    environment: str = Field(description="Runtime environment name.")
    timestamp: datetime = Field(description="Current UTC timestamp of the health response.")
    database: str = Field(
        default="not_configured",
        description="Database connection status (connected, disconnected, or not_configured).",
    )


class ErrorResponse(BaseModel):
    """Standardized error response payload."""

    detail: str
    error_code: str
