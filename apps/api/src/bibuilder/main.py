from fastapi import APIRouter, FastAPI

from bibuilder.modules import health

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
    app.include_router(api)
    return app


app = create_app()
