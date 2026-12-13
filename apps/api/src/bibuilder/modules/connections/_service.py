from fastapi import status
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core.config import get_settings
from bibuilder.core.errors import ApiError
from bibuilder.modules.connections import _crypto, _target
from bibuilder.modules.connections._models import Connection
from bibuilder.modules.connections._schemas import ConnectionCreate, ConnectionDetails

SAMPLE_HOST = "sampledb"
SAMPLE_DATABASE = "sampledb"
SAMPLE_ROLE = "sample_reader"
SAMPLE_NAME = "Sample database"


def _name_taken(name: str) -> ApiError:
    return ApiError(
        status.HTTP_409_CONFLICT,
        "name_taken",
        f'There is already a connection called "{name}". Choose another name.',
    )


async def list_all(session: AsyncSession) -> list[Connection]:
    return list(await session.scalars(select(Connection).order_by(Connection.name)))


async def get(session: AsyncSession, connection_id: int) -> Connection:
    connection = await session.get(Connection, connection_id)
    if connection is None:
        raise ApiError(
            status.HTTP_404_NOT_FOUND, "connection_not_found", "This connection does not exist."
        )
    return connection


def details_of(connection: Connection) -> ConnectionDetails:
    return ConnectionDetails.model_validate(
        {
            "host": connection.host,
            "port": connection.port,
            "database": connection.database,
            "username": connection.username,
            "password": _crypto.decrypt(connection.password_encrypted),
            "tls_mode": connection.tls_mode,
        }
    )


async def create(session: AsyncSession, data: ConnectionCreate) -> Connection:
    _crypto.require_key()
    if await session.scalar(select(Connection.id).where(Connection.name == data.name)):
        raise _name_taken(data.name)
    await _target.check(data)
    connection = Connection(
        **data.model_dump(exclude={"password"}),
        password_encrypted=_crypto.encrypt(data.password.get_secret_value()),
    )
    session.add(connection)
    try:
        await session.commit()
    except IntegrityError:
        raise _name_taken(data.name) from None
    return connection


def is_bundled_sample(connection: Connection) -> bool:
    return connection.host == SAMPLE_HOST and connection.database == SAMPLE_DATABASE


async def create_sample(session: AsyncSession) -> Connection:
    existing = await list_all(session)
    if any(is_bundled_sample(c) for c in existing):
        raise ApiError(
            status.HTTP_409_CONFLICT, "sample_exists", "The sample database is already added."
        )
    names = {c.name for c in existing}
    name = SAMPLE_NAME
    suffix = 2
    while name in names:
        name = f"{SAMPLE_NAME} {suffix}"
        suffix += 1
    return await create(
        session,
        ConnectionCreate(
            name=name,
            host=SAMPLE_HOST,
            database=SAMPLE_DATABASE,
            username=SAMPLE_ROLE,
            password=SecretStr(get_settings().sampledb_reader_password.get_secret_value()),
            tls_mode="disable",
            is_sample=True,
        ),
    )


async def delete(session: AsyncSession, connection_id: int) -> None:
    await session.delete(await get(session, connection_id))
    await session.commit()
