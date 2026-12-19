from fastapi import APIRouter, FastAPI

from bibuilder.core.errors import install_error_handlers
from bibuilder.modules import connections, dashboards, health, questions

API_PREFIX = "/api"


def create_app() -> FastAPI:
    app = FastAPI(
        title="ai-sql-bi-builder",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
    )
    api = APIRouter(prefix=API_PREFIX)
    api.include_router(health.router)
    api.include_router(connections.router)
    api.include_router(questions.router)
    api.include_router(dashboards.router)
    app.include_router(api)
    # connections must not import dashboards, which depends on it (docs/architecture.md).
    connections.register_usage("dashboards", dashboards.using_connection)
    install_error_handlers(app)
    return app


app = create_app()
