"""Providers against stubbed HTTP servers, and the fallback rule. No real LLM is called."""

import asyncio
import json
import logging
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any

import pytest
from pydantic import SecretStr

from bibuilder.core.errors import ApiError
from bibuilder.modules.llm import (
    InvalidAnswer,
    LLMError,
    LLMProvider,
    NotConfigured,
    ProviderChain,
    ProviderRefused,
    ProviderUnavailable,
    SqlAnswer,
    build_chain,
    check_provider,
)
from bibuilder.modules.llm import _gemini as gemini_module
from bibuilder.modules.llm import _groq as groq_module
from bibuilder.modules.settings import RuntimeSettings

KEY = "test-key-value"
GOOD = json.dumps({"sql": "select 1", "explanation": "One."})


class Stub:
    """A local HTTP server that answers every POST the same way and keeps the requests."""

    def __init__(self) -> None:
        self.status = 200
        self.body: Any = {}
        self.requests: list[dict[str, Any]] = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                size = int(self.headers["Content-Length"])
                stub.requests.append(json.loads(self.rfile.read(size)))
                data = json.dumps(stub.body).encode()
                self.send_response(stub.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture
def stub(monkeypatch: pytest.MonkeyPatch) -> Iterator[Stub]:
    stub = Stub()
    Thread(target=stub.server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GROQ_BASE_URL", stub.url)
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", stub.url)
    yield stub
    stub.server.shutdown()
    stub.server.server_close()


def provider(name: str, key: str = KEY) -> LLMProvider:
    if name == "groq":
        return groq_module.GroqProvider(SecretStr(key), "m")
    return gemini_module.GeminiProvider(SecretStr(key), "m")


def reply(name: str, text: str) -> dict[str, Any]:
    if name == "groq":
        message = {"role": "assistant", "content": text}
        choice = {"index": 0, "finish_reason": "stop", "message": message}
        return {
            "id": "1",
            "object": "chat.completion",
            "created": 1,
            "model": "m",
            "choices": [choice],
        }
    return {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]}}]}


both = pytest.mark.parametrize("name", ["groq", "gemini"])


@both
async def test_reads_the_answer(stub: Stub, name: str) -> None:
    stub.body = reply(name, GOOD)
    assert await provider(name).write_sql("q?", "table t") == SqlAnswer(
        sql="select 1", explanation="One."
    )
    sent = json.dumps(stub.requests)
    assert "q?" in sent and "table t" in sent


@both
async def test_asks_for_a_chart_and_passes_it_on_unchecked(stub: Stub, name: str) -> None:
    chart = {"type": "bar", "x": "k", "y": ["v"], "series": None, "title": "T"}
    stub.body = reply(name, json.dumps({"sql": "select 1", "explanation": "One.", "chart": chart}))
    assert (await provider(name).write_sql("q", "s")).chart == chart
    assert '"chart"' in json.dumps(stub.requests[0])


@both
@pytest.mark.parametrize("chart", ["nonsense", 3, {"type": "radar"}, None])
async def test_a_wrong_chart_never_costs_the_answer(stub: Stub, name: str, chart: object) -> None:
    stub.body = reply(name, json.dumps({"sql": "select 1", "explanation": "One.", "chart": chart}))
    answer = await provider(name).write_sql("q", "s")
    assert (answer.sql, answer.chart) == ("select 1", chart)


@both
@pytest.mark.parametrize(
    "text",
    [
        "",
        "select 1",
        "{}",
        '{"sql": "select 1"}',
        '{"sql": 1, "explanation": "x"}',
        '{"sql": "select 1", "explanation": " "}',
        '{"sql": "select \\u0000", "explanation": "x"}',
        '{"sql": "select 1", "explan',
    ],
)
async def test_output_outside_the_schema_is_an_error(stub: Stub, name: str, text: str) -> None:
    stub.body = reply(name, text)
    with pytest.raises(InvalidAnswer):
        await provider(name).write_sql("q", "s")


async def test_groq_failing_its_own_schema_check_is_an_invalid_answer(stub: Stub) -> None:
    stub.status, stub.body = 400, {"error": {"code": "json_validate_failed", "message": "x"}}
    with pytest.raises(InvalidAnswer):
        await provider("groq").write_sql("q", "s")


@both
async def test_a_blocked_gemini_or_empty_groq_answer_is_an_error(stub: Stub, name: str) -> None:
    stub.body = {**reply(name, GOOD), "choices": [], "candidates": []}
    with pytest.raises(InvalidAnswer):
        await provider(name).write_sql("q", "s")


@both
@pytest.mark.parametrize(
    ("status", "expected", "words"),
    [
        (400, ProviderRefused, "_MODEL"),
        (401, ProviderRefused, "_API_KEY"),
        (403, ProviderRefused, "_API_KEY"),
        (404, ProviderRefused, "_MODEL"),
        (413, ProviderUnavailable, "limit"),
        (429, ProviderUnavailable, "limit"),
        (500, ProviderUnavailable, "not available"),
        (503, ProviderUnavailable, "not available"),
    ],
)
async def test_status_decides_the_error_and_nothing_is_retried(
    stub: Stub, name: str, status: int, expected: type[Exception], words: str
) -> None:
    stub.status, stub.body = status, {"error": {"code": status, "message": f"{KEY} secret text"}}
    with pytest.raises(expected, match=words) as error:
        await provider(name).write_sql("q", "s")
    assert KEY not in str(error.value) and "secret" not in str(error.value)
    assert len(stub.requests) == 1


async def test_gemini_reports_a_wrong_key_as_400(stub: Stub) -> None:
    stub.status = 400
    stub.body = {"error": {"code": 400, "details": [{"reason": "API_KEY_INVALID"}]}}
    with pytest.raises(ProviderRefused, match="GEMINI_API_KEY"):
        await provider("gemini").write_sql("q", "s")


@both
async def test_connection_failure_and_timeout_are_unavailable(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setenv("GROQ_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "http://127.0.0.1:1")
    with pytest.raises(ProviderUnavailable):
        await provider(name).write_sql("q", "s")

    async def hang(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await reader.read()
        writer.close()

    server = await asyncio.start_server(hang, "127.0.0.1", 0)
    url = f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"
    monkeypatch.setenv("GROQ_BASE_URL", url)
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", url)
    monkeypatch.setattr(groq_module, "TIMEOUT_S", 0.2)
    monkeypatch.setattr(gemini_module, "TIMEOUT_S", 1)
    with pytest.raises(ProviderUnavailable):
        await provider(name).write_sql("q", "s")
    server.close()


@both
async def test_no_key_names_the_variable_without_calling(stub: Stub, name: str) -> None:
    with pytest.raises(NotConfigured, match=f"{name.upper()}_API_KEY"):
        await provider(name, key="").write_sql("q", "s")
    assert stub.requests == []


class Fake:
    model = "fake-model"

    def __init__(self, name: str, outcome: SqlAnswer | Exception) -> None:
        self.name = name
        self.outcome = outcome
        self.calls = 0

    async def write_sql(self, question: str, schema: str) -> SqlAnswer:
        self.calls += 1
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


ANSWER = SqlAnswer(sql="select 1", explanation="One.")


async def test_the_fallback_answers_when_the_main_provider_is_unavailable() -> None:
    main, fallback = Fake("Main", ProviderUnavailable("Limit.")), Fake("Second", ANSWER)
    answer = await ProviderChain(main, fallback).write_sql("q", "s")
    assert (answer.provider, answer.sql) == ("Second", "select 1")
    assert (main.calls, fallback.calls) == (1, 1)


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (ProviderRefused("Check the key."), "llm_refused"),
        (InvalidAnswer("Unusable."), "llm_invalid_answer"),
        (NotConfigured("Set the key."), "llm_not_configured"),
    ],
)
async def test_other_errors_do_not_use_the_fallback(error: Exception, code: str) -> None:
    fallback = Fake("Second", ANSWER)
    with pytest.raises(ApiError) as raised:
        await ProviderChain(Fake("Main", error), fallback).write_sql("q", "s")
    assert (raised.value.code, raised.value.message) == (code, str(error))
    assert fallback.calls == 0


@pytest.mark.parametrize("second", [ProviderUnavailable("Down."), NotConfigured("Set X.")])
async def test_one_error_when_both_fail(second: Exception) -> None:
    chain = ProviderChain(Fake("Main", ProviderUnavailable("Limit.")), Fake("Second", second))
    with pytest.raises(ApiError) as raised:
        await chain.write_sql("q", "s")
    assert raised.value.code == "llm_unavailable"
    assert "Limit." in raised.value.message and str(second) in raised.value.message


async def test_without_a_fallback_the_error_is_returned() -> None:
    with pytest.raises(ApiError) as raised:
        await ProviderChain(Fake("Main", ProviderUnavailable("Limit."))).write_sql("q", "s")
    assert raised.value.code == "llm_unavailable"


async def test_logs_hold_no_prompt_key_or_provider_text(
    stub: Stub, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    stub.status, stub.body = 429, {"error": {"code": 429, "message": "provider text"}}
    chain = ProviderChain(provider("groq"), provider("gemini"))
    with caplog.at_level(logging.INFO), pytest.raises(ApiError):
        await chain.write_sql("private question", "private schema")
    assert "Groq (m) failed" in caplog.text
    for secret in (KEY, "private question", "private schema", "provider text"):
        assert secret not in caplog.text


def test_the_default_chain_builds_without_keys() -> None:
    assert isinstance(build_chain(RuntimeSettings().chain_config()), ProviderChain)


# The settings check (F016).


@both
async def test_the_check_sends_only_the_fixed_prompt(stub: Stub, name: str) -> None:
    stub.body = reply(name, "OK")
    await check_provider(name, SecretStr(KEY), "m")  # type: ignore[arg-type]
    assert len(stub.requests) == 1
    sent = json.dumps(stub.requests[0])
    assert "Reply with the word OK." in sent
    assert KEY not in sent and "schema" not in sent.lower().replace("json_schema", "")


@both
@pytest.mark.parametrize(
    ("status", "message"),
    [
        (401, "{label} refused the API key."),
        (404, "{label} does not know the model m."),
        (429, "{label} reached its usage limit"),
        (503, "{label} is not available right now."),
    ],
)
async def test_the_check_explains_a_refusal_without_env_hints(
    stub: Stub, name: str, status: int, message: str
) -> None:
    stub.status, stub.body = status, {"error": {"code": status, "message": f"{KEY} secret"}}
    label = name.capitalize()
    with pytest.raises(LLMError) as error:
        await check_provider(name, SecretStr(KEY), "m")  # type: ignore[arg-type]
    assert str(error.value).startswith(message.format(label=label))
    assert KEY not in str(error.value) and "_API_KEY" not in str(error.value)


async def test_the_check_reads_gemini_wrong_key_400_as_refused(stub: Stub) -> None:
    stub.status = 400
    stub.body = {"error": {"code": 400, "details": [{"reason": "API_KEY_INVALID"}]}}
    with pytest.raises(ProviderRefused, match=r"^Gemini refused the API key\.$"):
        await check_provider("gemini", SecretStr(KEY), "m")


@both
async def test_the_check_without_a_key_calls_nothing(stub: Stub, name: str) -> None:
    with pytest.raises(NotConfigured, match="has no API key"):
        await check_provider(name, SecretStr(""), "m")  # type: ignore[arg-type]
    assert stub.requests == []
