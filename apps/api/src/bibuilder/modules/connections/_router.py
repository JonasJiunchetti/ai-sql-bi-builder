from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.db import get_session
from bibuilder.modules.accounts import require_role
from bibuilder.modules.connections import _introspection, _query, _service, _target
from bibuilder.modules.connections._schemas import (
    ConnectionCreate,
    ConnectionDetails,
    ConnectionList,
    ConnectionOut,
    ConnectionTestResult,
    DatabaseSchema,
    QueryRequest,
    QueryResult,
)
from bibuilder.modules.settings import CurrentRuntime
from bibuilder.modules.sqlguard import guard

router = APIRouter(prefix="/connections", tags=["connections"])

Session = Annotated[AsyncSession, Depends(get_session)]

# Builders read connections and query them; only admins add, test and delete (F012).
Builder = Depends(require_role("builder", "open connections or run SQL"))
Admin = Depends(require_role("admin", "add, test or delete connections"))


@router.get("", dependencies=[Builder])
async def list_connections(session: Session) -> ConnectionList:
    connections = await _service.list_all(session)
    return ConnectionList(
        connections=[ConnectionOut.model_validate(c) for c in connections],
        sample_available=not any(_service.is_bundled_sample(c) for c in connections),
    )


@router.post("", dependencies=[Admin], status_code=status.HTTP_201_CREATED)
async def create_connection(data: ConnectionCreate, session: Session) -> ConnectionOut:
    return ConnectionOut.model_validate(await _service.create(session, data))


@router.post("/test", dependencies=[Admin])
async def test_connection(data: ConnectionDetails) -> ConnectionTestResult:
    await _target.check(data)
    return ConnectionTestResult()


@router.post("/sample", dependencies=[Admin], status_code=status.HTTP_201_CREATED)
async def create_sample_connection(session: Session) -> ConnectionOut:
    return ConnectionOut.model_validate(await _service.create_sample(session))


@router.delete("/{connection_id}", dependencies=[Admin], status_code=status.HTTP_204_NO_CONTENT)
async def delete_connection(connection_id: int, session: Session, force: bool = False) -> None:
    await _service.delete(session, connection_id, force=force)


@router.get("/{connection_id}/schema", dependencies=[Builder])
async def get_schema(connection_id: int, session: Session) -> DatabaseSchema:
    connection = await _service.get(session, connection_id)
    return await _introspection.read_schema(_service.details_of(connection))


@router.post("/{connection_id}/query", dependencies=[Builder])
async def query_connection(
    connection_id: int, data: QueryRequest, session: Session, runtime: CurrentRuntime
) -> QueryResult:
    connection = await _service.get(session, connection_id)
    query = guard(data.sql, row_cap=runtime.settings.query_row_limit)
    return await _query.run_query(
        _service.details_of(connection), query, runtime.settings.query_timeout_ms
    )
