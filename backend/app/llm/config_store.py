"""LLM 本地配置存储、校验、脱敏与生效合并。

优先级：settings.local.json（可通过 SETTINGS_LOCAL_PATH 覆盖） > .env > ProviderSpec 默认值。
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from app.config import Settings, get_settings
from app.llm.providers.registry import get_provider_spec


@dataclass(frozen=True)
class LLMRuntimeConfig:
    provider: str
    base_url: str
    model: str
    api_key: str
    timeout_seconds: float

    @property
    def fingerprint(self) -> str:
        raw = f"{self.provider}|{self.base_url}|{self.model}|{self.api_key}|{self.timeout_seconds}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def mask_api_key(api_key: str) -> str:
    cleaned = api_key.strip()
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:3]}…{cleaned[-4:]}"


def validate_base_url(base_url: str, *, allow_empty: bool = False) -> str:
    cleaned = base_url.strip().rstrip("/")
    if not cleaned:
        if allow_empty:
            return ""
        raise ValueError("base_url 不能为空")
    if len(cleaned) > 300:
        raise ValueError("base_url 长度不能超过 300 个字符")

    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("base_url 仅支持 http 或 https 协议")
    if not parsed.hostname:
        raise ValueError("base_url 缺少有效主机名")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("base_url 不允许内嵌账号或密码")
    return cleaned


def resolve_local_config_path(settings: Settings | None = None) -> Path:
    env_override = os.environ.get("SETTINGS_LOCAL_PATH", "").strip()
    if env_override:
        return Path(env_override)
    active_settings = settings or get_settings()
    return Path(active_settings.settings_local_path)


def read_local_overrides(path: Path | None = None) -> dict[str, object]:
    target = path or resolve_local_config_path()
    if not target.exists():
        return {}
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def load_effective_llm_config(
    settings: Settings | None = None,
    *,
    local_path: Path | None = None,
) -> LLMRuntimeConfig:
    active_settings = settings or get_settings()
    overrides = read_local_overrides(local_path or resolve_local_config_path(active_settings))

    provider_raw = str(overrides.get("provider") or active_settings.llm_provider).strip().lower()
    spec = get_provider_spec(provider_raw)

    if "base_url" in overrides and overrides["base_url"] is not None:
        base_url = str(overrides["base_url"]).strip().rstrip("/")
    elif active_settings.llm_base_url and provider_raw == active_settings.llm_provider.strip().lower():
        base_url = active_settings.llm_base_url.strip().rstrip("/")
    else:
        base_url = spec.default_base_url if spec else active_settings.llm_base_url.strip().rstrip("/")

    if "model" in overrides and str(overrides["model"]).strip():
        model = str(overrides["model"]).strip()
    elif active_settings.llm_model and provider_raw == active_settings.llm_provider.strip().lower():
        model = active_settings.llm_model.strip()
    else:
        model = spec.default_model if spec else active_settings.llm_model.strip()

    if "api_key" in overrides and overrides["api_key"] is not None:
        api_key = str(overrides["api_key"]).strip()
    else:
        api_key = active_settings.llm_api_key.strip()

    timeout_val = overrides.get("timeout_seconds", active_settings.llm_timeout_seconds)
    try:
        timeout_seconds = float(timeout_val)
    except (TypeError, ValueError):
        timeout_seconds = active_settings.llm_timeout_seconds
    if timeout_seconds <= 0:
        timeout_seconds = active_settings.llm_timeout_seconds

    return LLMRuntimeConfig(
        provider=provider_raw,
        base_url=base_url,
        model=model,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
    )


def save_local_llm_config(
    *,
    provider: str,
    base_url: str,
    model: str,
    api_key: str | None = None,
    clear_api_key: bool = False,
    timeout_seconds: float | None = None,
    settings: Settings | None = None,
    local_path: Path | None = None,
) -> LLMRuntimeConfig:
    provider_id = provider.strip().lower()
    spec = get_provider_spec(provider_id)
    if spec is None:
        raise ValueError(f"不支持的 provider：{provider!r}")

    cleaned_model = model.strip()
    if not cleaned_model or len(cleaned_model) > 120:
        raise ValueError("model 不能为空且长度不能超过 120")

    cleaned_url = validate_base_url(base_url, allow_empty=(spec.protocol == "mock"))

    active_settings = settings or get_settings()
    target = local_path or resolve_local_config_path(active_settings)
    existing = read_local_overrides(target)

    if clear_api_key:
        final_key = ""
    elif api_key is not None and api_key.strip():
        final_key = api_key.strip()
    elif "api_key" in existing and existing["api_key"] is not None:
        final_key = str(existing["api_key"]).strip()
    else:
        final_key = active_settings.llm_api_key.strip()

    final_timeout = (
        timeout_seconds
        if timeout_seconds is not None and timeout_seconds > 0
        else float(existing.get("timeout_seconds", active_settings.llm_timeout_seconds))
    )

    payload = {
        "provider": provider_id,
        "base_url": cleaned_url,
        "model": cleaned_model,
        "api_key": final_key,
        "timeout_seconds": final_timeout,
    }

    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_suffix(target.suffix + ".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, target)
    try:
        os.chmod(target, 0o600)
    except OSError:
        # Windows 文件系统不支持 POSIX 0600 权限位，忽略即可。
        pass

    return load_effective_llm_config(active_settings, local_path=target)
