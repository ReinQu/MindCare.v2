import json
import os

import httpx
import pytest

from app.config import Settings
from app.llm.client import (
    MockLLMClient,
    OpenAICompatClient,
    build_llm_client,
    drop_missing_ssl_cert_env,
)
from app.llm.errors import LLMConfigError, LLMError


def test_drop_missing_ssl_cert_env_removes_broken_path(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "missing-cacert.pem"))

    drop_missing_ssl_cert_env()

    assert "SSL_CERT_FILE" not in os.environ


def test_drop_missing_ssl_cert_env_keeps_existing_path(monkeypatch, tmp_path) -> None:
    existing = tmp_path / "cacert.pem"
    existing.write_text("", encoding="utf-8")
    monkeypatch.setenv("SSL_CERT_FILE", str(existing))

    drop_missing_ssl_cert_env()

    assert os.environ["SSL_CERT_FILE"] == str(existing)


def test_mock_records_messages_and_returns_reply() -> None:
    client = MockLLMClient("固定回答")
    messages = [{"role": "user", "content": "你好"}]

    assert client.complete(messages) == "固定回答"
    assert client.calls == [messages]


def test_openai_compat_client_parses_success_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        body = json.loads(request.content)
        assert body["model"] == "deepseek-chat"
        assert body["messages"][0]["content"] == "你好"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "你好，我是模型"}}]},
        )

    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenAICompatClient(
        base_url="https://api.deepseek.com/v1/",
        api_key="test-key",
        model="deepseek-chat",
        http_client=http_client,
    )
    try:
        assert client.complete([{"role": "user", "content": "你好"}]) == "你好，我是模型"
    finally:
        http_client.close()


def test_complete_drops_broken_ssl_cert_env(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("SSL_CERT_FILE", str(tmp_path / "missing-cacert.pem"))
    http_client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"choices": [{"message": {"content": "正常回答"}}]},
            )
        )
    )
    client = OpenAICompatClient(
        base_url="https://api.deepseek.com/v1",
        api_key="test-key",
        model="deepseek-chat",
        http_client=http_client,
    )
    try:
        assert client.complete([{"role": "user", "content": "你好"}]) == "正常回答"
    finally:
        http_client.close()

    assert "SSL_CERT_FILE" not in os.environ


def test_openai_compat_client_raises_on_http_error() -> None:
    http_client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(401, text="unauthorized"))
    )
    client = OpenAICompatClient(
        base_url="https://api.deepseek.com/v1",
        api_key="bad-key",
        model="deepseek-chat",
        http_client=http_client,
    )
    try:
        with pytest.raises(LLMError, match="401"):
            client.complete([{"role": "user", "content": "你好"}])
    finally:
        http_client.close()


def test_openai_compat_client_raises_on_malformed_json() -> None:
    http_client = httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, text="not json"))
    )
    client = OpenAICompatClient(
        base_url="https://api.deepseek.com/v1",
        api_key="test-key",
        model="deepseek-chat",
        http_client=http_client,
    )
    try:
        with pytest.raises(LLMError, match="格式"):
            client.complete([{"role": "user", "content": "你好"}])
    finally:
        http_client.close()


def test_missing_api_key_raises_config_error() -> None:
    client = OpenAICompatClient(
        base_url="https://api.deepseek.com/v1",
        api_key="",
        model="deepseek-chat",
    )

    with pytest.raises(LLMConfigError, match="LLM_API_KEY"):
        client.complete([{"role": "user", "content": "你好"}])


def test_build_llm_client_by_provider() -> None:
    assert isinstance(build_llm_client(Settings(llm_provider="mock")), MockLLMClient)
    assert isinstance(
        build_llm_client(Settings(llm_provider="openai", llm_api_key="x")),
        OpenAICompatClient,
    )

    with pytest.raises(LLMConfigError, match="LLM_PROVIDER"):
        build_llm_client(Settings(llm_provider="nope"))
