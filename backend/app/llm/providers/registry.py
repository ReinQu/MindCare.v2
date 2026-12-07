"""模型服务商注册表。

通过声明式 ProviderSpec 统一管理协议类型、默认地址、推荐模型及密钥要求，
新增兼容服务商时只需在此注册，无需改动路由或前端逻辑。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

ProtocolKind = Literal["openai", "anthropic", "mock"]


@dataclass(frozen=True)
class ProviderSpec:
    id: str
    label: str
    protocol: ProtocolKind
    default_base_url: str
    default_model: str
    models: tuple[str, ...]
    requires_key: bool


PROVIDERS: tuple[ProviderSpec, ...] = (
    ProviderSpec(
        id="deepseek",
        label="DeepSeek",
        protocol="openai",
        default_base_url="https://api.deepseek.com/v1",
        default_model="deepseek-chat",
        models=("deepseek-chat", "deepseek-reasoner"),
        requires_key=True,
    ),
    ProviderSpec(
        id="openai",
        label="OpenAI / 兼容服务",
        protocol="openai",
        default_base_url="https://api.openai.com/v1",
        default_model="gpt-4o-mini",
        models=("gpt-4o-mini", "gpt-4.1-mini", "deepseek-chat"),
        requires_key=True,
    ),
    ProviderSpec(
        id="ollama",
        label="Ollama（本机模型）",
        protocol="openai",
        default_base_url="http://127.0.0.1:11434/v1",
        default_model="qwen2.5:7b",
        models=("qwen2.5:7b", "llama3.1:8b", "deepseek-r1:7b"),
        requires_key=False,
    ),
    ProviderSpec(
        id="anthropic",
        label="Anthropic Claude",
        protocol="anthropic",
        default_base_url="https://api.anthropic.com",
        default_model="claude-3-5-haiku-latest",
        models=("claude-3-5-haiku-latest", "claude-sonnet-4-20250514"),
        requires_key=True,
    ),
    ProviderSpec(
        id="mock",
        label="Mock（离线演示）",
        protocol="mock",
        default_base_url="",
        default_model="mock-v2",
        models=("mock-v2",),
        requires_key=False,
    ),
)

_PROVIDER_MAP: dict[str, ProviderSpec] = {spec.id: spec for spec in PROVIDERS}


def list_provider_specs() -> list[ProviderSpec]:
    return list(PROVIDERS)


def get_provider_spec(provider_id: str) -> ProviderSpec | None:
    return _PROVIDER_MAP.get(provider_id.strip().lower())
