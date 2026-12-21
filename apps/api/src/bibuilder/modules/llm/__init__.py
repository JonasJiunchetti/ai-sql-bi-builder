"""Turns a question and a schema into SQL through an LLM provider, with one fallback."""

from bibuilder.modules.llm._chain import Answer, ChainConfig, ProviderChain, build_chain
from bibuilder.modules.llm._check import check_provider
from bibuilder.modules.llm._types import (
    InvalidAnswer,
    LLMError,
    LLMProvider,
    NotConfigured,
    ProviderRefused,
    ProviderUnavailable,
    SqlAnswer,
)

__all__ = [
    "Answer",
    "ChainConfig",
    "InvalidAnswer",
    "LLMError",
    "LLMProvider",
    "NotConfigured",
    "ProviderChain",
    "ProviderRefused",
    "ProviderUnavailable",
    "SqlAnswer",
    "build_chain",
    "check_provider",
]
