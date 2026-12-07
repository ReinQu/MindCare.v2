import pytest
from fastapi.testclient import TestClient

from app.llm.client import (
    MockLLMClient,
    OpenAICompatClient,
    get_llm_client,
    reset_llm_client_cache,
)
from app.llm.config_store import mask_api_key
from app.llm.telemetry import UsageTelemetry, get_usage_telemetry
from app.main import app
from app.routers.settings import get_local_config_path


@pytest.fixture
def settings_client(tmp_path, monkeypatch):
    local_file = tmp_path / "settings.local.json"
    monkeypatch.setenv("SETTINGS_LOCAL_PATH", str(local_file))
    telemetry = UsageTelemetry(maxlen=20)

    app.dependency_overrides[get_local_config_path] = lambda: local_file
    app.dependency_overrides[get_usage_telemetry] = lambda: telemetry
    reset_llm_client_cache()
    client = TestClient(app)
    try:
        yield client, local_file, telemetry
    finally:
        client.close()
        app.dependency_overrides.clear()
        reset_llm_client_cache()


def test_mask_api_key() -> None:
    assert mask_api_key("") == ""
    assert mask_api_key("short") == "****"
    assert mask_api_key("sk-1234567890abcd") == "sk-…abcd"


def test_put_and_get_llm_settings_never_exposes_plaintext_key(settings_client) -> None:
    client, local_file, _ = settings_client
    secret = "sk-super-secret-9876"

    put_resp = client.put(
        "/api/settings/llm",
        json={
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "api_key": secret,
        },
    )
    assert put_resp.status_code == 200
    body = put_resp.json()
    assert body["provider"] == "deepseek"
    assert body["has_api_key"] is True
    assert body["api_key_masked"] == "sk-…9876"
    assert secret not in put_resp.text
    assert local_file.exists()

    # 留空 api_key 应保留旧密钥
    keep_resp = client.put(
        "/api/settings/llm",
        json={
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-reasoner",
            "api_key": "",
        },
    )
    assert keep_resp.status_code == 200
    assert keep_resp.json()["model"] == "deepseek-reasoner"
    assert keep_resp.json()["has_api_key"] is True
    assert keep_resp.json()["api_key_masked"] == "sk-…9876"

    # clear_api_key=True 应清除密钥
    clear_resp = client.put(
        "/api/settings/llm",
        json={
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "clear_api_key": True,
        },
    )
    assert clear_resp.status_code == 200
    assert clear_resp.json()["has_api_key"] is False
    assert clear_resp.json()["api_key_masked"] == ""


@pytest.mark.parametrize(
    "bad_url",
    [
        "ftp://example.com/v1",
        "https://user:pass@api.deepseek.com/v1",
        "not-a-url",
    ],
)
def test_put_settings_rejects_invalid_base_url(settings_client, bad_url: str) -> None:
    client, _, _ = settings_client

    resp = client.put(
        "/api/settings/llm",
        json={
            "provider": "openai",
            "base_url": bad_url,
            "model": "gpt-4o-mini",
        },
    )
    assert resp.status_code == 422


def test_get_llm_client_rebuilds_when_config_changes(settings_client) -> None:
    client, _, _ = settings_client

    client.put(
        "/api/settings/llm",
        json={"provider": "mock", "base_url": "", "model": "mock-v2"},
    )
    first = get_llm_client()
    assert isinstance(first, MockLLMClient)
    assert get_llm_client() is first

    client.put(
        "/api/settings/llm",
        json={
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "api_key": "sk-test-12345678",
        },
    )
    second = get_llm_client()
    assert isinstance(second, OpenAICompatClient)
    assert second is not first


def test_llm_connection_test_mock_and_missing_key(settings_client) -> None:
    client, _, _ = settings_client

    ok_resp = client.post(
        "/api/settings/llm/test",
        json={"provider": "mock", "base_url": "", "model": "mock-v2"},
    )
    assert ok_resp.status_code == 200
    ok_body = ok_resp.json()
    assert ok_body["ok"] is True
    assert ok_body["provider"] == "mock"
    assert ok_body["latency_ms"] >= 0

    fail_resp = client.post(
        "/api/settings/llm/test",
        json={
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "api_key": "",
        },
    )
    assert fail_resp.status_code == 200
    fail_body = fail_resp.json()
    assert fail_body["ok"] is False
    assert "LLM_API_KEY" in (fail_body["error"] or "")


def test_usage_endpoint_returns_records_without_content(settings_client) -> None:
    client, _, telemetry = settings_client
    telemetry.record(
        provider="deepseek",
        model="deepseek-chat",
        stream=True,
        ttft_ms=180.5,
        total_ms=920.2,
        prompt_tokens=100,
        completion_tokens=45,
        ok=True,
    )

    resp = client.get("/api/settings/llm/usage")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["provider"] == "deepseek"
    assert item["ttft_ms"] == 180.5
    assert item["prompt_tokens"] == 100
    assert set(item.keys()) == {
        "timestamp",
        "provider",
        "model",
        "stream",
        "ttft_ms",
        "total_ms",
        "prompt_tokens",
        "completion_tokens",
        "ok",
        "error_code",
    }
