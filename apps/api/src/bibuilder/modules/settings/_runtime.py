"""One cached `Runtime` per app, rebuilt when the settings version moves (foundations Part B,
"Runtime settings": a save in any instance applies on the next request, without a restart)."""

import asyncio
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from sqlalchemy.ext.asyncio import AsyncSession

from bibuilder.core import redact
from bibuilder.core.db import get_session
from bibuilder.modules.llm import ProviderChain, build_chain
from bibuilder.modules.settings._schemas import RuntimeSettings
from bibuilder.modules.settings._service import load, read_version


@dataclass(frozen=True)
class Runtime:
    settings: RuntimeSettings
    chain: ProviderChain


class RuntimeCache:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._version: int | None = None
        self._runtime: Runtime | None = None

    async def get(self, session: AsyncSession) -> Runtime:
        version = await read_version(session)
        runtime = self._runtime
        if runtime is not None and self._version == version:
            return runtime
        async with self._lock:
            if self._runtime is not None and self._version == version:
                return self._runtime
            loaded = await load(session)
            redact.set_secrets(loaded.secrets)
            self._runtime = Runtime(loaded.settings, build_chain(loaded.settings.chain_config()))
            self._version = version
            return self._runtime


def install(app: FastAPI) -> None:
    redact.install()
    app.state.runtime_cache = RuntimeCache()


async def current_runtime(
    request: Request, session: Annotated[AsyncSession, Depends(get_session)]
) -> Runtime:
    cache: RuntimeCache = request.app.state.runtime_cache
    return await cache.get(session)


CurrentRuntime = Annotated[Runtime, Depends(current_runtime)]
