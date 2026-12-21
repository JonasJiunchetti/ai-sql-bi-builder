import asyncio

import groq
from pydantic import SecretStr

from bibuilder.modules.llm._prompt import SYSTEM_PROMPT, user_prompt
from bibuilder.modules.llm._types import (
    ANSWER_SCHEMA,
    CHECK_PROMPT,
    CHECK_TOKENS,
    TIMEOUT_S,
    SqlAnswer,
    check_failed,
    error_for_status,
    invalid_answer,
    no_answer,
    no_check_key,
    parse_answer,
    require_key,
)

# Counts towards the free tier's 8K tokens per minute together with the prompt.
MAX_OUTPUT_TOKENS = 3_000


class GroqProvider:
    name = "Groq"

    def __init__(self, api_key: SecretStr, model: str) -> None:
        self._api_key = api_key
        self.model = model

    async def write_sql(self, question: str, schema: str) -> SqlAnswer:
        key = self._api_key.get_secret_value()
        require_key(self.name, key)
        try:
            async with (
                asyncio.timeout(TIMEOUT_S),
                groq.AsyncGroq(api_key=key, max_retries=0, timeout=TIMEOUT_S) as client,
            ):
                completion = await client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt(question, schema)},
                    ],
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "sql_answer",
                            "strict": True,
                            "schema": ANSWER_SCHEMA,
                        },
                    },
                    max_completion_tokens=MAX_OUTPUT_TOKENS,
                    temperature=0,
                )
        except groq.APIStatusError as error:
            if error.status_code == 400 and _error_code(error) == "json_validate_failed":
                raise invalid_answer(self.name) from None
            raise error_for_status(self.name, error.status_code) from None
        except groq.APIResponseValidationError:
            raise invalid_answer(self.name) from None
        except TimeoutError, groq.APIConnectionError:
            raise no_answer(self.name) from None
        return parse_answer(
            self.name, completion.choices[0].message.content if completion.choices else None
        )

    async def check(self) -> None:
        """One minimal call with a fixed prompt: are this key and model accepted?"""
        key = self._api_key.get_secret_value()
        if not key:
            raise no_check_key(self.name)
        try:
            async with (
                asyncio.timeout(TIMEOUT_S),
                groq.AsyncGroq(api_key=key, max_retries=0, timeout=TIMEOUT_S) as client,
            ):
                await client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": CHECK_PROMPT}],
                    max_completion_tokens=CHECK_TOKENS,
                )
        except groq.APIStatusError as error:
            raise check_failed(self.name, self.model, error.status_code) from None
        except groq.APIResponseValidationError:
            return  # Groq answered 200: key and model were accepted.
        except TimeoutError, groq.APIConnectionError:
            raise no_answer(self.name) from None


def _error_code(error: groq.APIStatusError) -> str | None:
    body = error.body
    detail = body.get("error", body) if isinstance(body, dict) else None
    code = detail.get("code") if isinstance(detail, dict) else None
    return code if isinstance(code, str) else None
