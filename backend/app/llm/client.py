"""LLM 客户端入口：多 Provider 策略分发 + 配置指纹缓存热切换。"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from typing import Protocol

from app.config import Settings, get_settings
from app.llm.config_store import LLMRuntimeConfig, load_effective_llm_config
from app.llm.errors import LLMConfigError
from app.llm.providers.anthropic import AnthropicClient
from app.llm.providers.base import drop_missing_ssl_cert_env
from app.llm.providers.mock import MockLLMClient
from app.llm.providers.openai_compat import OpenAICompatClient
from app.llm.providers.registry import get_provider_spec


class LLMClient(Protocol):
    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> str: ...

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> Iterator[str]: ...


def build_llm_client_from_config(config: LLMRuntimeConfig) -> LLMClient:
    spec = get_provider_spec(config.provider)
    if spec is None:
        raise LLMConfigError(
            f"不支持的 LLM_PROVIDER：{config.provider!r}；"
            "可选 mock / deepseek / openai / ollama / anthropic"
        )

    if spec.protocol == "mock":
        return MockLLMClient(model=config.model or spec.default_model)

    if spec.protocol == "openai":
        return OpenAICompatClient(
            base_url=config.base_url or spec.default_base_url,
            api_key=config.api_key,
            model=config.model or spec.default_model,
            timeout=config.timeout_seconds,
            requires_key=spec.requires_key,
            provider_id=spec.id,
        )

    if spec.protocol == "anthropic":
        return AnthropicClient(
            base_url=config.base_url or spec.default_base_url,
            api_key=config.api_key,
            model=config.model or spec.default_model,
            timeout=config.timeout_seconds,
        )

    raise LLMConfigError(f"不支持的协议：{spec.protocol!r}")


def build_llm_client(settings: Settings) -> LLMClient:
    """按 Settings 构造客户端（保留 v1 签名，兼容已有测试与评测脚本）。"""
    config = LLMRuntimeConfig(
        provider=settings.llm_provider.strip().lower(),
        base_url=settings.llm_base_url.strip().rstrip("/"),
        model=settings.llm_model.strip(),
        api_key=settings.llm_api_key.strip(),
        timeout_seconds=settings.llm_timeout_seconds,
    )
    return build_llm_client_from_config(config)


_cache_lock = threading.Lock()
_cached_fingerprint: str | None = None
_cached_client: LLMClient | None = None


def get_llm_client() -> LLMClient:
    """按生效配置指纹缓存客户端；修改设置后自动重建，无需重启服务。"""
    global _cached_fingerprint, _cached_client
    config = load_effective_llm_config(get_settings())
    fingerprint = config.fingerprint
    with _cache_lock:
        if _cached_client is None or _cached_fingerprint != fingerprint:
            _cached_client = build_llm_client_from_config(config)
            _cached_fingerprint = fingerprint
        return _cached_client


def reset_llm_client_cache() -> None:
    global _cached_fingerprint, _cached_client
    with _cache_lock:
        _cached_fingerprint = None
        _cached_client = None


__all__ = [
    "AnthropicClient",
    "LLMClient",
    "MockLLMClient",
    "OpenAICompatClient",
    "build_llm_client",
    "build_llm_client_from_config",
    "drop_missing_ssl_cert_env",
    "get_llm_client",
    "reset_llm_client_cache",
]
