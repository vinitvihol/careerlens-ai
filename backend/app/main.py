import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.matching import router as matching_router
from app.api.routes.resumes import router as resumes_router
from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def create_app(app_settings: Settings | None = None) -> FastAPI:
    """Construct and configure the CareerLens AI FastAPI application."""
    cfg = app_settings or get_settings()
    is_production = (cfg.ENVIRONMENT or "").strip().lower() == "production"

    application = FastAPI(
        title=cfg.PROJECT_NAME,
        version=cfg.APP_VERSION,
        description=(
            "Backend API for CareerLens AI — AI-powered resume analysis, "
            "intelligent job matching, skill gap identification, and application tracking."
        ),
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
    )

    private_prefixes = (
        f"{cfg.API_PREFIX}/auth",
        f"{cfg.API_PREFIX}/resumes",
        f"{cfg.API_PREFIX}/matches",
    )

    @application.middleware("http")
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if any(request.url.path.startswith(prefix) for prefix in private_prefixes):
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    @application.exception_handler(HTTPException)
    async def http_exception_handler(
        _request: Request, exc: HTTPException
    ) -> JSONResponse:
        """Return consistent JSON formatting for HTTP exceptions."""
        return JSONResponse(
            status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
            content={
                "detail": str(exc.detail),
                "error_code": f"HTTP_{exc.status_code}",
            },
        )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Return clear validation feedback without echoing sensitive inputs."""
        sensitive_fields = {"password", "secret", "token"}
        sanitized_errors = []
        for err in exc.errors():
            cleaned = dict(err)
            loc_parts = {str(part).lower() for part in cleaned.get("loc", ())}
            if loc_parts & sensitive_fields:
                cleaned.pop("input", None)
            sanitized_errors.append(cleaned)

        return JSONResponse(
            status_code=422,
            content={
                "detail": "Request validation failed.",
                "error_code": "VALIDATION_ERROR",
                "errors": jsonable_encoder(sanitized_errors),
            },
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        """Catch unexpected errors without leaking internal details."""
        logger.exception("Unhandled server error: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An unexpected internal server error occurred.",
                "error_code": "INTERNAL_SERVER_ERROR",
            },
        )

    @application.get("/", tags=["Root"], summary="API Root")
    def read_root() -> dict[str, str]:
        """Provide basic service info and links to docs and health check."""
        info = {
            "service": cfg.PROJECT_NAME,
            "version": cfg.APP_VERSION,
            "health": f"{cfg.API_PREFIX}/health",
        }
        if not is_production:
            info["docs"] = "/docs"
        return info

    application.include_router(health_router, prefix=cfg.API_PREFIX)
    application.include_router(auth_router, prefix=cfg.API_PREFIX)
    application.include_router(resumes_router, prefix=cfg.API_PREFIX)
    application.include_router(jobs_router, prefix=cfg.API_PREFIX)
    application.include_router(matching_router, prefix=cfg.API_PREFIX)

    return application


app = create_app(settings)
