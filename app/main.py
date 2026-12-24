import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.health import router as health_router
from app.api.schemas import ServiceInfo
from app.api.v1.router import router as api_router
from app.api.v1.router import v2_reports_router
from app.core.config import Settings
from app.core.database import build_engine

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        config = settings if settings is not None else Settings()
        application.title = config.app_name
        application.state.settings = config
        application.state.engine = build_engine(config)
        try:
            yield
        finally:
            application.state.engine.dispose()

    application = FastAPI(
        title=settings.app_name if settings else "CAH Hospital API",
        version="0.5.0",
        description=(
            "Central hospital API for shared reference data, departmental services, and reports. "
            "All /api/v1 and /api/v2 endpoints require the X-API-Key header. "
            "Report date ranges include start_date. The v2 Thai medicine reports also include "
            "end_date."
        ),
        openapi_tags=[
            {
                "name": "API Directory",
                "description": "Service information and available API modules.",
            },
            {"name": "Reference Data", "description": "Reference data shared across departments."},
            {
                "name": "Thai Traditional Medicine",
                "description": "Procedure activity, billing allocation, copay, and exclusions.",
            },
            {"name": "Pharmacy", "description": "Medication dispensing and prescriber reports."},
            {"name": "Inpatient Care", "description": "Inpatient dashboard indicators."},
            {"name": "Health", "description": "Application health and database readiness."},
        ],
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def no_store(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        # Do not log SQL, connection strings, bind parameters or patient identifiers.
        logger.warning("Database request failed (%s)", type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail": "Database unavailable"})

    @application.get(
        "/",
        response_model=ServiceInfo,
        tags=["API Directory"],
        summary="Get hospital API information",
    )
    def service_info(request: Request) -> ServiceInfo:
        return ServiceInfo(name=request.app.title, version=request.app.version)

    application.include_router(health_router)
    application.include_router(api_router)
    application.include_router(v2_reports_router)
    return application


app = create_app()
