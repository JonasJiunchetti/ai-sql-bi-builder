"""Who uses a connection. Modules that depend on `connections` register here, so deleting a
connection can name what it would remove without `connections` importing them
(docs/architecture.md, "Dashboards")."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class ConnectionUser:
    id: int
    name: str


UsageCheck = Callable[[AsyncSession, int], Awaitable[list[ConnectionUser]]]

_checks: dict[str, UsageCheck] = {}


def register_usage(kind: str, check: UsageCheck) -> None:
    """`kind` names the field of the refusal, for example "dashboards". Registering twice keeps
    the last check, so building the app more than once is harmless."""
    _checks[kind] = check


async def users_of(session: AsyncSession, connection_id: int) -> dict[str, list[ConnectionUser]]:
    """Only the kinds that have at least one user."""
    found = {kind: await check(session, connection_id) for kind, check in _checks.items()}
    return {kind: users for kind, users in found.items() if users}
