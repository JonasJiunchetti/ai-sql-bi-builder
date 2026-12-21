"""The provider interface, its answer and its errors."""

from typing import Annotated, Any, Protocol

from pydantic import BaseModel, StringConstraints, ValidationError, field_validator

from bibuilder.modules.charts import SPEC_JSON_SCHEMA

# Enough for two providers plus a query before nginx cuts the request (docs/architecture.md).
TIMEOUT_S = 20

# Groq's strict mode needs every field required and no extra ones, so "no SQL" is null.
ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "sql": {"type": ["string", "null"]},
        "explanation": {"type": "string"},
        "chart": SPEC_JSON_SCHEMA,
    },
    "required": ["sql", "explanation", "chart"],
    "additionalProperties": False,
}


class LLMError(Exception):
    """The message is shown to the user. It never holds the provider's own text, which can quote
    the prompt or the key."""


class ProviderUnavailable(LLMError):
    """Quota or availability. The only error that the fallback is for."""


class NotConfigured(LLMError):
    """The provider has no API key."""


class ProviderRefused(LLMError):
    """The key, the model or the request is wrong. Trying elsewhere would hide the mistake."""


class InvalidAnswer(LLMError):
    """The output does not match the schema."""


class SqlAnswer(BaseModel):
    sql: Annotated[str, StringConstraints(max_length=20_000, pattern=r"^[^\x00]*$")] | None
    """None when the schema cannot answer the question. The explanation then says why."""
    explanation: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5_000)
    ]
    chart: Any = None
    """The suggested chart as the model wrote it. Checked by the charts module once the query
    ran, so a wrong chart never costs the answer."""

    @field_validator("sql")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return value.strip() or None if value else None


class LLMProvider(Protocol):
    @property
    def name(self) -> str:
        """Shown to the user, for example Groq."""

    @property
    def model(self) -> str: ...

    async def write_sql(self, question: str, schema: str) -> SqlAnswer:
        """Raises an LLMError."""


def parse_answer(provider: str, text: str | None) -> SqlAnswer:
    try:
        return SqlAnswer.model_validate_json(text or "")
    except ValidationError:
        # "from None": the validation error quotes the output.
        raise invalid_answer(provider) from None


def invalid_answer(provider: str) -> InvalidAnswer:
    return InvalidAnswer(
        f"{provider} returned an answer the app cannot use, so nothing ran. "
        "Try again or rephrase the question."
    )


def error_for_status(provider: str, code: int) -> LLMError:
    """What an HTTP status means. Key problems differ per provider and are handled before."""
    prefix = provider.upper()
    if code in (401, 403):
        return ProviderRefused(f"{provider} did not accept the API key. Check {prefix}_API_KEY.")
    # Groq answers 413 when one request is larger than the tokens allowed per minute.
    if code in (413, 429):
        return ProviderUnavailable(f"{provider} reached its usage limit.")
    if code in (408, 409) or code >= 500:
        return ProviderUnavailable(f"{provider} is not available right now.")
    if code == 404:
        return ProviderRefused(f"{provider} does not know this model. Check {prefix}_MODEL.")
    return ProviderRefused(
        f"{provider} refused the request (status {code}). "
        f"Check that {prefix}_MODEL supports structured output."
    )


CHECK_PROMPT = "Reply with the word OK."
"""The only text a settings check sends: never a question, schema or value (F016)."""
CHECK_TOKENS = 16


def check_failed(provider: str, model: str, code: int) -> LLMError:
    """What an HTTP status means for a settings check. Unlike error_for_status, it points at
    the values on the Settings page, not at .env."""
    if code in (401, 403):
        return ProviderRefused(f"{provider} refused the API key.")
    if code == 404:
        return ProviderRefused(f"{provider} does not know the model {model}.")
    if code in (413, 429):
        return ProviderUnavailable(
            f"{provider} reached its usage limit, so the key could not be checked. Try again later."
        )
    if code in (408, 409) or code >= 500:
        return ProviderUnavailable(f"{provider} is not available right now. Try again later.")
    return ProviderRefused(f"{provider} refused the request (status {code}).")


def no_check_key(provider: str) -> NotConfigured:
    return NotConfigured(f"{provider} has no API key.")


def no_answer(provider: str) -> ProviderUnavailable:
    return ProviderUnavailable(f"{provider} did not answer.")


def require_key(provider: str, key: str) -> None:
    if not key:
        variable = f"{provider.upper()}_API_KEY"
        raise NotConfigured(
            f"{provider} has no API key. Set {variable} in .env and run bin/dev up."
        )
