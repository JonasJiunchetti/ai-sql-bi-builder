"""What a user owns that must not be lost when they leave or become a viewer.

`dashboards` depends on `accounts`, so `accounts` cannot import it. As with the connection usage
hook (M2), the module that owns things registers here and `main.create_app()` wires it up
(docs/architecture.md, "Accounts and access").
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class Holding:
    id: int
    name: str


@dataclass(frozen=True)
class Holdings:
    owned: Callable[[AsyncSession, int], Awaitable[list[Holding]]]
    """What the user owns, by name."""
    count_by_user: Callable[[AsyncSession], Awaitable[dict[int, int]]]
    """How many each user owns; users who own none may be left out."""
    hand_over: Callable[[AsyncSession, int, int], Awaitable[None]]
    """Moves everything from the first user to the second. Does not commit."""


_registered: dict[str, Holdings] = {}


def register_holdings(kind: str, holdings: Holdings) -> None:
    """`kind` names the field of a refusal, e.g. "dashboards". Registering twice keeps the last."""
    _registered[kind] = holdings


async def owned_by(db: AsyncSession, user_id: int) -> dict[str, list[Holding]]:
    """Only the kinds the user owns something of."""
    found = {kind: await h.owned(db, user_id) for kind, h in _registered.items()}
    return {kind: items for kind, items in found.items() if items}


async def counts(db: AsyncSession) -> dict[str, dict[int, int]]:
    return {kind: await h.count_by_user(db) for kind, h in _registered.items()}


async def hand_over(db: AsyncSession, from_id: int, to_id: int) -> None:
    for holdings in _registered.values():
        await holdings.hand_over(db, from_id, to_id)
