from typing import Any

from fastapi import APIRouter, Depends, FastAPI
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse

from bibuilder.core.errors import install_error_handlers
from bibuilder.modules import accounts, connections, dashboards, health, questions, settings

API_PREFIX = "/api"

OPEN_ROUTES = frozenset({("GET", "/api/health"), ("POST", "/api/auth/login")})
"""The only routes that need no session (docs/foundations.md Part B, constraint 2)."""


def _docs_router(app: FastAPI) -> APIRouter:
    """The API description, for signed-in users only."""
    docs = APIRouter(include_in_schema=False)

    @docs.get("/openapi.json")
    async def openapi() -> dict[str, Any]:
        return app.openapi()

    @docs.get("/docs")
    async def swagger() -> HTMLResponse:
        return get_swagger_ui_html(openapi_url=f"{API_PREFIX}/openapi.json", title=app.title)

    return docs


def create_app() -> FastAPI:
    app = FastAPI(title="ai-sql-bi-builder", openapi_url=None, docs_url=None, redoc_url=None)
    # Requests that change data from another site's page are refused everywhere.
    api = APIRouter(prefix=API_PREFIX, dependencies=[Depends(accounts.check_origin)])
    api.include_router(health.router)
    # Login is open; the other auth routes declare `signed_in` themselves.
    api.include_router(accounts.auth_router)
    # Everything else needs a signed-in user by default; routes raise the role they need.
    signed_in = APIRouter(dependencies=[Depends(accounts.require_role("viewer", "use the app"))])
    signed_in.include_router(accounts.users_router)
    signed_in.include_router(connections.router)
    signed_in.include_router(questions.router)
    signed_in.include_router(dashboards.router)
    signed_in.include_router(settings.router)
    signed_in.include_router(_docs_router(app))
    api.include_router(signed_in)
    app.include_router(api)
    # connections must not import dashboards, which depends on it (docs/architecture.md).
    connections.register_usage("dashboards", dashboards.using_connection)
    # Likewise accounts must not import dashboards: a leaving user's dashboards are handed over.
    accounts.register_holdings(
        "dashboards",
        accounts.Holdings(
            owned=dashboards.owned_by,
            count_by_user=dashboards.count_by_owner,
            hand_over=dashboards.hand_over,
        ),
    )
    settings.install(app)
    install_error_handlers(app)
    return app


app = create_app()
