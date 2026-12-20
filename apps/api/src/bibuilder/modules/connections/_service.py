from fastapi import status
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core import crypto
from bibuilder.core.config import get_settings
from bibuilder.core.errors import ApiError
from bibuilder.modules.connections import _crypto, _target, _usage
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


class PasswordUnreadableError(Exception):
    """Raised by `rotate_passwords`; carries the connection's name, never its password."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.name = name


async def rotate_passwords(session: AsyncSession) -> int:
    """Encrypt every stored password again with the first key. The caller commits, so rotation
    of every kind of secret is one transaction; a password no key can read stops it."""
    connections = await session.scalars(
        select(Connection).order_by(Connection.id).with_for_update()
    )
    count = 0
    for connection in connections:
        try:
            connection.password_encrypted = crypto.rotate(connection.password_encrypted)
        except crypto.UnreadableError:
            raise PasswordUnreadableError(connection.name) from None
        count += 1
    await session.flush()
    return count


async def delete(session: AsyncSession, connection_id: int, *, force: bool) -> None:
    """Without `force`, a connection that something uses is kept and the refusal lists the users.
    With it, the database cascade removes them in the same transaction."""
    # The row lock makes anything that starts using the connection meanwhile wait for this delete.
    connection = await session.get(Connection, connection_id, with_for_update=True)
    if connection is None:
        await get(session, connection_id)  # raises the usual 404
        return
    if not force and (users := await _usage.users_of(session, connection_id)):
        name = connection.name  # the rollback expires the row
        await session.rollback()
        raise _in_use(name, users)
    await session.delete(connection)
    await session.commit()


def _in_use(name: str, users: dict[str, list[_usage.ConnectionUser]]) -> ApiError:
    listed = [f'"{user.name}"' for group in users.values() for user in group]
    noun = "dashboard" if len(listed) == 1 else "dashboards"
    return ApiError(
        status.HTTP_409_CONFLICT,
        "connection_in_use",
        f'"{name}" is used by {len(listed)} {noun}: {", ".join(listed)}. '
        f"Deleting it also deletes the {noun} and their charts.",
        extra={
            kind: [{"id": user.id, "name": user.name} for user in group]
            for kind, group in users.items()
        },
    )
