"""Asks the main provider and, only for quota or availability errors, the fallback once."""

import logging
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import status
from pydantic import SecretStr

from bibuilder.core.config import LLMProviderName
from bibuilder.core.errors import ApiError
from bibuilder.modules.llm._fake import FakeProvider
from bibuilder.modules.llm._gemini import GeminiProvider
from bibuilder.modules.llm._groq import GroqProvider
from bibuilder.modules.llm._types import (
    InvalidAnswer,
    LLMError,
    LLMProvider,
    NotConfigured,
    ProviderUnavailable,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Answer:
    sql: str | None
    explanation: str
    provider: str
    model: str
    chart: Any = None
    """Unchecked: see SqlAnswer.chart."""


class ProviderChain:
    def __init__(self, main: LLMProvider, fallback: LLMProvider | None = None) -> None:
        self._main = main
        self._fallback = fallback

    async def write_sql(self, question: str, schema: str) -> Answer:
        try:
            return await _ask(self._main, question, schema)
        except ProviderUnavailable as error:
            if self._fallback is None:
                raise _unavailable(f"{error} Try again in a minute.") from None
            main_error = error
        except LLMError as error:
            raise _api_error(error) from None
        try:
            return await _ask(self._fallback, question, schema)
        except LLMError as error:
            raise _unavailable(
                f"No AI model could answer. {main_error} Then the fallback was tried: {error}"
            ) from None


async def _ask(provider: LLMProvider, question: str, schema: str) -> Answer:
    try:
        answer = await provider.write_sql(question, schema)
    except LLMError as error:
        # Our own messages only: no prompt, key or provider text.
        logger.warning("%s (%s) failed: %s", provider.name, provider.model, error)
        raise
    return Answer(answer.sql, answer.explanation, provider.name, provider.model, answer.chart)


def _unavailable(message: str) -> ApiError:
    return ApiError(status.HTTP_503_SERVICE_UNAVAILABLE, "llm_unavailable", message)


def _api_error(error: LLMError) -> ApiError:
    if isinstance(error, NotConfigured):
        return ApiError(status.HTTP_503_SERVICE_UNAVAILABLE, "llm_not_configured", str(error))
    code = "llm_invalid_answer" if isinstance(error, InvalidAnswer) else "llm_refused"
    return ApiError(status.HTTP_502_BAD_GATEWAY, code, str(error))


@dataclass(frozen=True)
class ChainConfig:
    """What the chain is built from. The settings module passes it in (foundations Part B,
    "Runtime settings"); this module reads no settings itself."""

    provider: LLMProviderName
    fallback: LLMProviderName | Literal[""]
    groq_api_key: SecretStr
    groq_model: str
    gemini_api_key: SecretStr
    gemini_model: str


def build_chain(config: ChainConfig) -> ProviderChain:
    def build(name: LLMProviderName) -> LLMProvider:
        if name == "fake":
            return FakeProvider()
        if name == "groq":
            return GroqProvider(config.groq_api_key, config.groq_model)
        return GeminiProvider(config.gemini_api_key, config.gemini_model)

    main, fallback = config.provider, config.fallback
    return ProviderChain(
        build(main), build(fallback) if fallback and fallback != main and main != "fake" else None
    )
