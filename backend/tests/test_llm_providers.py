import json

import httpx
import pytest

from app.llm.errors import LLMError
from app.llm.providers.anthropic import AnthropicClient
from app.llm.providers.mock import MockLLMClient
from app.llm.providers.openai_compat import OpenAICompatClient
from app.llm.telemetry import UsageTelemetry


class _MidStreamBrokenByteStream(httpx.SyncByteStream):
    """先吐出一帧合法 SSE，再抛出网络中断，验证已吐字后绝不重试。"""

    def __iter__(self):
        yield b'data: {"choices":[{"delta":{"content":"\xe5\x89\x8d\xe5\x8d\x8a\xe6\xae\xb5"}}]}\n\n'
        raise httpx.ReadTimeout("mid-stream timeout")


def test_mock_stream_chunks_and_records_telemetry() -> None:
    telemetry = UsageTelemetry(maxlen=5)
    client = MockLLMClient("一二三四五六七八九十甲乙", chunk_size=5, telemetry=telemetry)

    chunks = list(client.stream([{"role": "user", "content": "hi"}]))

    assert chunks == ["一二三四五", "六七八九十", "甲乙"]
    recent = telemetry.recent()
    assert len(recent) == 1
    assert recent[0].provider == "mock"
    assert recent[0].stream is True
    assert recent[0].ok is True
    assert recent[0].ttft_ms is not None


def test_openai_stream_parses_sse_and_usage() -> None:
    telemetry = UsageTelemetry(maxlen=5)
    sse_body = (
        'data: {"choices":[{"delta":{"content":"你好"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"世界"}}]}\n\n'
        'data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":4}}\n\n'
        "data: [DONE]\n\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["stream"] is True
        assert body["stream_options"] == {"include_usage": True}
        return httpx.Response(200, content=sse_body.encode("utf-8"))

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenAICompatClient(
        base_url="https://api.deepseek.com/v1",
        api_key="sk-test-12345678",
        model="deepseek-chat",
        provider_id="deepseek",
        http_client=http_client,
        retry_base_delay=0.0,
        telemetry=telemetry,
    )
    try:
        chunks = list(client.stream([{"role": "user", "content": "hi"}]))
    finally:
        http_client.close()

    assert chunks == ["你好", "世界"]
    record = telemetry.recent()[0]
    assert record.provider == "deepseek"
    assert record.ok is True
    assert record.prompt_tokens == 12
    assert record.completion_tokens == 4
    assert record.ttft_ms is not None


def test_openai_stream_retries_once_before_first_token_on_503() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503, text="busy")
        return httpx.Response(
            200,
            content=b'data: {"choices":[{"delta":{"content":"ok"}}]}\n\ndata: [DONE]\n\n',
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenAICompatClient(
        base_url="https://api.deepseek.com/v1",
        api_key="sk-test",
        model="deepseek-chat",
        http_client=http_client,
        max_retries=1,
        retry_base_delay=0.0,
        telemetry=UsageTelemetry(),
    )
    try:
        assert "".join(client.stream([{"role": "user", "content": "hi"}])) == "ok"
    finally:
        http_client.close()

    assert calls == 2


def test_openai_stream_never_retries_after_emitting_first_token() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, stream=_MidStreamBrokenByteStream())

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenAICompatClient(
        base_url="https://api.deepseek.com/v1",
        api_key="sk-test",
        model="deepseek-chat",
        http_client=http_client,
        max_retries=1,
        retry_base_delay=0.0,
        telemetry=UsageTelemetry(),
    )
    emitted: list[str] = []
    try:
        with pytest.raises(LLMError):
            for part in client.stream([{"role": "user", "content": "hi"}]):
                emitted.append(part)
    finally:
        http_client.close()

    assert emitted == ["前半段"]
    assert calls == 1


def test_ollama_compat_allows_empty_api_key() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "Authorization" not in request.headers
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "本地回复"}}]},
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenAICompatClient(
        base_url="http://127.0.0.1:11434/v1",
        api_key="",
        model="qwen2.5:7b",
        requires_key=False,
        provider_id="ollama",
        http_client=http_client,
        telemetry=UsageTelemetry(),
    )
    try:
        assert client.complete([{"role": "user", "content": "hi"}]) == "本地回复"
    finally:
        http_client.close()


def test_anthropic_complete_splits_system_and_headers() -> None:
    telemetry = UsageTelemetry()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/messages"
        assert request.headers["x-api-key"] == "sk-ant-test"
        assert request.headers["anthropic-version"] == "2023-06-01"
        body = json.loads(request.content)
        assert body["system"] == "你是温和的助手"
        assert body["messages"] == [{"role": "user", "content": "你好"}]
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "你好呀"}],
                "usage": {"input_tokens": 15, "output_tokens": 6},
            },
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = AnthropicClient(
        base_url="https://api.anthropic.com",
        api_key="sk-ant-test",
        model="claude-3-5-haiku-latest",
        http_client=http_client,
        telemetry=telemetry,
    )
    try:
        reply = client.complete(
            [
                {"role": "system", "content": "你是温和的助手"},
                {"role": "user", "content": "你好"},
            ]
        )
    finally:
        http_client.close()

    assert reply == "你好呀"
    rec = telemetry.recent()[0]
    assert rec.provider == "anthropic"
    assert rec.prompt_tokens == 15
    assert rec.completion_tokens == 6


def test_anthropic_stream_parses_deltas_and_retries_429() -> None:
    telemetry = UsageTelemetry()
    calls = 0
    sse_body = (
        "event: message_start\n"
        'data: {"type":"message_start","message":{"usage":{"input_tokens":20}}}\n\n'
        "event: content_block_delta\n"
        'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"先深呼吸"}}\n\n'
        "event: content_block_delta\n"
        'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"，慢慢来"}}\n\n'
        "event: message_delta\n"
        'data: {"type":"message_delta","usage":{"output_tokens":9}}\n\n'
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, text="rate limited")
        return httpx.Response(200, content=sse_body.encode("utf-8"))

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = AnthropicClient(
        base_url="https://api.anthropic.com/v1",
        api_key="sk-ant-test",
        model="claude-3-5-haiku-latest",
        http_client=http_client,
        max_retries=1,
        retry_base_delay=0.0,
        telemetry=telemetry,
    )
    try:
        chunks = list(client.stream([{"role": "user", "content": "紧张"}]))
    finally:
        http_client.close()

    assert calls == 2
    assert chunks == ["先深呼吸", "，慢慢来"]
    rec = telemetry.recent()[0]
    assert rec.prompt_tokens == 20
    assert rec.completion_tokens == 9


def test_usage_telemetry_ring_buffer_keeps_latest_n() -> None:
    telemetry = UsageTelemetry(maxlen=3)
    for idx in range(5):
        telemetry.record(
            provider="mock",
            model=f"m-{idx}",
            stream=False,
            total_ms=float(idx),
            ok=True,
        )

    models = [item.model for item in telemetry.recent()]
    assert models == ["m-4", "m-3", "m-2"]
