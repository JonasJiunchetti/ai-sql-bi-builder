from collections.abc import AsyncIterator

from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError

from bibuilder.core.db import get_session
from bibuilder.main import create_app


async def test_health_reports_ok_when_database_is_reachable(client: AsyncClient) -> None:
    response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


class _BrokenSession:
    async def execute(self, *_: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


async def _broken_session() -> AsyncIterator[_BrokenSession]:
    yield _BrokenSession()


async def test_health_reports_503_when_database_is_unreachable() -> None:
    app = create_app()
    app.dependency_overrides[get_session] = _broken_session

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "database": "error"}
