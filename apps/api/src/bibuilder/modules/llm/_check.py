from typing import Literal

from pydantic import SecretStr

from bibuilder.modules.llm._gemini import GeminiProvider
from bibuilder.modules.llm._groq import GroqProvider


async def check_provider(name: Literal["groq", "gemini"], api_key: SecretStr, model: str) -> None:
    """Asks the provider for a few tokens with a fixed prompt. Raises an LLMError with a reason
    that never quotes the key; returns when the key and model are accepted."""
    provider = GroqProvider(api_key, model) if name == "groq" else GeminiProvider(api_key, model)
    await provider.check()
