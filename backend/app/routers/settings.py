"""模型配置热切换、连通性测试与调用可观测性路由。"""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from app.config import get_settings
from app.llm.client import (
    LLMClient,
    build_llm_client_from_config,
    reset_llm_client_cache,
)
from app.llm.config_store import (
    LLMRuntimeConfig,
    load_effective_llm_config,
    mask_api_key,
    resolve_local_config_path,
    save_local_llm_config,
    validate_base_url,
)
from app.llm.errors import LLMError
from app.llm.providers.registry import get_provider_spec, list_provider_specs
from app.llm.telemetry import UsageTelemetry, get_usage_telemetry
from app.schemas import (
    LLMSettingsOut,
    LLMSettingsUpdate,
    LLMTestOut,
    LLMTestRequest,
    ProviderSpecOut,
    UsageListOut,
    UsageRecordOut,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])

TEST_PING_MESSAGES = [{"role": "user", "content": "请只回复两个字：OK"}]


def get_local_config_path() -> Path:
    return resolve_local_config_path(get_settings())


def _provider_specs_out() -> list[ProviderSpecOut]:
    return [
        ProviderSpecOut(
            id=spec.id,
            label=spec.label,
            protocol=spec.protocol,
            default_base_url=spec.default_base_url,
            default_model=spec.default_model,
            models=list(spec.models),
            requires_key=spec.requires_key,
        )
        for spec in list_provider_specs()
    ]


def _to_settings_out(config: LLMRuntimeConfig) -> LLMSettingsOut:
    return LLMSettingsOut(
        provider=config.provider,
        base_url=config.base_url,
        model=config.model,
        has_api_key=bool(config.api_key),
        api_key_masked=mask_api_key(config.api_key),
        timeout_seconds=config.timeout_seconds,
        providers=_provider_specs_out(),
    )


@router.get("/llm", response_model=LLMSettingsOut)
def read_llm_settings(
    local_path: Path = Depends(get_local_config_path),
) -> LLMSettingsOut:
    config = load_effective_llm_config(get_settings(), local_path=local_path)
    return _to_settings_out(config)


@router.put("/llm", response_model=LLMSettingsOut)
def update_llm_settings(
    payload: LLMSettingsUpdate,
    local_path: Path = Depends(get_local_config_path),
) -> LLMSettingsOut:
    try:
        config = save_local_llm_config(
            provider=payload.provider,
            base_url=payload.base_url,
            model=payload.model,
            api_key=payload.api_key,
            clear_api_key=payload.clear_api_key,
            timeout_seconds=payload.timeout_seconds,
            settings=get_settings(),
            local_path=local_path,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    reset_llm_client_cache()
    return _to_settings_out(config)


def build_test_client(config: LLMRuntimeConfig) -> LLMClient:
    return build_llm_client_from_config(config)


@router.post("/llm/test", response_model=LLMTestOut)
def test_llm_connection(
    payload: LLMTestRequest | None = None,
    local_path: Path = Depends(get_local_config_path),
) -> LLMTestOut:
    current = load_effective_llm_config(get_settings(), local_path=local_path)

    provider = (payload.provider if payload and payload.provider else current.provider).strip().lower()
    spec = get_provider_spec(provider)
    if spec is None:
        raise HTTPException(status_code=422, detail=f"不支持的 provider：{provider!r}")

    raw_url = payload.base_url if payload and payload.base_url is not None else current.base_url
    try:
        base_url = validate_base_url(raw_url, allow_empty=(spec.protocol == "mock"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    model = (payload.model if payload and payload.model else current.model).strip()
    if not model:
        model = spec.default_model

    api_key = (
        payload.api_key.strip()
        if payload and payload.api_key and payload.api_key.strip()
        else current.api_key
    )
    timeout_seconds = (
        payload.timeout_seconds
        if payload and payload.timeout_seconds
        else current.timeout_seconds
    )

    test_config = LLMRuntimeConfig(
        provider=provider,
        base_url=base_url,
        model=model,
        api_key=api_key,
        timeout_seconds=timeout_seconds,
    )

    start = time.perf_counter()
    try:
        client = build_test_client(test_config)
        reply = client.complete(TEST_PING_MESSAGES, temperature=0.0)
    except LLMError as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return LLMTestOut(
            ok=False,
            provider=test_config.provider,
            model=test_config.model,
            latency_ms=latency_ms,
            error=str(exc),
        )

    latency_ms = round((time.perf_counter() - start) * 1000, 1)
    return LLMTestOut(
        ok=True,
        provider=test_config.provider,
        model=test_config.model,
        latency_ms=latency_ms,
        reply_preview=reply[:80],
    )


@router.get("/llm/usage", response_model=UsageListOut)
def read_llm_usage(
    telemetry: UsageTelemetry = Depends(get_usage_telemetry),
) -> UsageListOut:
    records = telemetry.recent()
    items = [
        UsageRecordOut(
            timestamp=item.timestamp,
            provider=item.provider,
            model=item.model,
            stream=item.stream,
            ttft_ms=item.ttft_ms,
            total_ms=item.total_ms,
            prompt_tokens=item.prompt_tokens,
            completion_tokens=item.completion_tokens,
            ok=item.ok,
            error_code=item.error_code,
        )
        for item in records
    ]
    return UsageListOut(items=items, total=len(items))
