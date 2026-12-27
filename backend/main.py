
from contextlib import asynccontextmanager
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import get_settings, ROOT_DIR
from backend.frontend_hosting import register_frontend
from backend.local_security import LocalBrowserGuard

from backend.api.v1.health import router as health_router
from backend.api.v1.monitoring import router as monitoring_router
from backend.api.v1.incidents import router as incidents_router
from backend.api.v1.analytics import router as analytics_router
from backend.api.v1.detection import router as detection_router
from backend.api.v1.live import router as live_router
from backend.services.live_monitor import LiveMonitoringManager


def create_app() -> FastAPI:

    settings = get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        try:
            yield
        finally:
            await asyncio.to_thread(application.state.live_monitor.shutdown)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI-powered PPE monitoring and "
            "occupational safety decision-support API."
        ),
        debug=False,
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.live_monitor = LiveMonitoringManager()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=[
            "GET",
            "POST",
            "PATCH",
            "OPTIONS",
        ],
        allow_headers=[
            "Content-Type",
            "Authorization",
        ],
    )

    app.add_middleware(
        LocalBrowserGuard,
        origins=settings.cors_origins,
        prefix=settings.api_prefix,
    )

    for router in (
        health_router,
        monitoring_router,
        incidents_router,
        analytics_router,
        detection_router,
        live_router,
    ):

        app.include_router(
            router,
            prefix=settings.api_prefix,
        )

    if settings.serve_frontend:
        register_frontend(app, ROOT_DIR / "frontend" / "dist")

    return app


app = create_app()
