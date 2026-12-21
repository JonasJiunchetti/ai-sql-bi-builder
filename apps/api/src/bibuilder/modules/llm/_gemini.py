import asyncio

import httpx
import httpx2
from google import genai
from google.genai import errors, types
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

# Includes the tokens the model thinks with.
MAX_OUTPUT_TOKENS = 8_000


class GeminiProvider:
    name = "Gemini"

    def __init__(self, api_key: SecretStr, model: str) -> None:
        self._api_key = api_key
        self.model = model

    async def write_sql(self, question: str, schema: str) -> SqlAnswer:
        key = self._api_key.get_secret_value()
        require_key(self.name, key)
        try:
            # The SDK does not retry unless retry options are given.
            async with (
                asyncio.timeout(TIMEOUT_S),
                genai.Client(
                    api_key=key,
                    enterprise=False,
                    http_options=types.HttpOptions(timeout=TIMEOUT_S * 1000),
                ).aio as client,
            ):
                response = await client.models.generate_content(
                    model=self.model,
                    contents=user_prompt(question, schema),
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_json_schema=ANSWER_SCHEMA,
                        max_output_tokens=MAX_OUTPUT_TOKENS,
                    ),
                )
        except errors.UnknownApiResponseError:
            raise invalid_answer(self.name) from None
        except errors.APIError as error:
            # Gemini reports a wrong key as a 400.
            code = 401 if "API_KEY_INVALID" in str(error.details) else error.code
            raise error_for_status(self.name, code) from None
        except TimeoutError, httpx.TransportError, httpx2.TransportError:
            raise no_answer(self.name) from None
        return parse_answer(self.name, response.text)

    async def check(self) -> None:
        """One minimal call with a fixed prompt: are this key and model accepted?"""
        key = self._api_key.get_secret_value()
        if not key:
            raise no_check_key(self.name)
        try:
            async with (
                asyncio.timeout(TIMEOUT_S),
                genai.Client(
                    api_key=key,
                    enterprise=False,
                    http_options=types.HttpOptions(timeout=TIMEOUT_S * 1000),
                ).aio as client,
            ):
                await client.models.generate_content(
                    model=self.model,
                    contents=CHECK_PROMPT,
                    config=types.GenerateContentConfig(max_output_tokens=CHECK_TOKENS),
                )
        except errors.UnknownApiResponseError:
            return  # Gemini answered: key and model were accepted.
        except errors.APIError as error:
            code = 401 if "API_KEY_INVALID" in str(error.details) else error.code
            raise check_failed(self.name, self.model, code) from None
        except TimeoutError, httpx.TransportError, httpx2.TransportError:
            raise no_answer(self.name) from None
