"""Anthropic Messages API 客户端（支持同步与 SSE 流式）。"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator

import httpx

from app.llm.errors import LLMConfigError, LLMError
from app.llm.providers.base import (
    compute_backoff_seconds,
    drop_missing_ssl_cert_env,
    is_retryable_status,
)
from app.llm.telemetry import UsageTelemetry, get_usage_telemetry

ANTHROPIC_VERSION = "2023-06-01"
DEFAULT_MAX_TOKENS = 1024


def _split_system_messages(
    messages: list[dict[str, str]],
) -> tuple[str | None, list[dict[str, str]]]:
    """Anthropic 要求 system 提示放在顶层字段，不能混在 messages 列表中。"""
    system_parts: list[str] = []
    conversation: list[dict[str, str]] = []
    for msg in messages:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if role == "system":
            if content.strip():
                system_parts.append(content.strip())
        elif role in {"user", "assistant"}:
            conversation.append({"role": role, "content": content})
    system_prompt = "\n\n".join(system_parts) if system_parts else None
    return system_prompt, conversation


class AnthropicClient:
    def __init__(
        self,
        *,
        base_url: str = "https://api.anthropic.com",
        api_key: str,
        model: str = "claude-3-5-haiku-latest",
        timeout: float = 60.0,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        http_client: httpx.Client | None = None,
        max_retries: int = 1,
        retry_base_delay: float = 0.4,
        telemetry: UsageTelemetry | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._max_tokens = max_tokens
        self._http_client = http_client
        self._max_retries = max(0, max_retries)
        self._retry_base_delay = retry_base_delay
        self._telemetry = telemetry or get_usage_telemetry()

    def _messages_url(self) -> str:
        if self._base_url.endswith("/v1"):
            return f"{self._base_url}/messages"
        return f"{self._base_url}/v1/messages"

    def _ensure_ready(self) -> None:
        drop_missing_ssl_cert_env()
        if not self._api_key:
            raise LLMConfigError(
                "LLM_API_KEY 未配置。请在设置页或 backend/.env 中填入 Anthropic API key。"
            )
        if not self._base_url:
            raise LLMConfigError("LLM_BASE_URL 未配置。")

    def _build_headers(self) -> dict[str, str]:
        return {
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "Content-Type": "application/json",
        }

    def _build_payload(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float,
        stream: bool,
    ) -> dict[str, object]:
        system_prompt, conversation = _split_system_messages(messages)
        payload: dict[str, object] = {
            "model": self._model,
            "max_tokens": self._max_tokens,
            "temperature": temperature,
            "messages": conversation,
        }
        if system_prompt:
            payload["system"] = system_prompt
        if stream:
            payload["stream"] = True
        return payload

    def _record_usage(
        self,
        *,
        stream: bool,
        start: float,
        ok: bool,
        ttft_ms: float | None = None,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        error_code: str | None = None,
    ) -> None:
        total_ms = (time.perf_counter() - start) * 1000
        self._telemetry.record(
            provider="anthropic",
            model=self._model,
            stream=stream,
            ttft_ms=ttft_ms,
            total_ms=total_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            ok=ok,
            error_code=error_code,
        )

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> str:
        self._ensure_ready()
        url = self._messages_url()
        headers = self._build_headers()
        payload = self._build_payload(messages, temperature=temperature, stream=False)
        start = time.perf_counter()

        response: httpx.Response | None = None
        for attempt in range(self._max_retries + 1):
            try:
                if self._http_client is not None:
                    response = self._http_client.post(url, headers=headers, json=payload)
                else:
                    with httpx.Client(timeout=self._timeout) as client:
                        response = client.post(url, headers=headers, json=payload)
            except httpx.HTTPError as exc:
                retryable = isinstance(exc, (httpx.TimeoutException, httpx.ConnectError))
                if retryable and attempt < self._max_retries:
                    time.sleep(compute_backoff_seconds(attempt, self._retry_base_delay))
                    continue
                self._record_usage(stream=False, start=start, ok=False, error_code="http_error")
                raise LLMError(f"调用 Anthropic 失败：{exc}") from exc

            if response.status_code >= 400:
                if is_retryable_status(response.status_code) and attempt < self._max_retries:
                    time.sleep(compute_backoff_seconds(attempt, self._retry_base_delay))
                    continue
                self._record_usage(
                    stream=False,
                    start=start,
                    ok=False,
                    error_code=f"http_{response.status_code}",
                )
                raise LLMError(f"Anthropic 返回 {response.status_code}：{response.text[:200]}")
            break

        assert response is not None
        try:
            data = response.json()
            blocks = data["content"]
            parts = [
                block["text"]
                for block in blocks
                if isinstance(block, dict) and block.get("type") == "text"
            ]
            content = "".join(parts).strip()
        except (KeyError, TypeError, ValueError) as exc:
            self._record_usage(stream=False, start=start, ok=False, error_code="malformed_json")
            raise LLMError("Anthropic 返回格式不符合预期") from exc

        if not content:
            self._record_usage(stream=False, start=start, ok=False, error_code="empty_content")
            raise LLMError("Anthropic 返回了空内容")

        usage = data.get("usage") if isinstance(data, dict) else None
        prompt_tokens = usage.get("input_tokens") if isinstance(usage, dict) else None
        completion_tokens = usage.get("output_tokens") if isinstance(usage, dict) else None
        elapsed_ms = (time.perf_counter() - start) * 1000
        self._record_usage(
            stream=False,
            start=start,
            ok=True,
            ttft_ms=elapsed_ms,
            prompt_tokens=prompt_tokens if isinstance(prompt_tokens, int) else None,
            completion_tokens=completion_tokens if isinstance(completion_tokens, int) else None,
        )
        return content

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> Iterator[str]:
        self._ensure_ready()
        url = self._messages_url()
        headers = self._build_headers()
        payload = self._build_payload(messages, temperature=temperature, stream=True)
        start = time.perf_counter()

        for attempt in range(self._max_retries + 1):
            emitted_any = False
            ttft_ms: float | None = None
            prompt_tokens: int | None = None
            completion_tokens: int | None = None
            should_retry = False

            try:
                if self._http_client is not None:
                    stream_ctx = self._http_client.stream(
                        "POST", url, headers=headers, json=payload
                    )
                    owned_client = None
                else:
                    owned_client = httpx.Client(timeout=self._timeout)
                    stream_ctx = owned_client.stream("POST", url, headers=headers, json=payload)

                try:
                    with stream_ctx as response:
                        if response.status_code >= 400:
                            body_text = response.read().decode("utf-8", errors="replace")[:200]
                            if (
                                is_retryable_status(response.status_code)
                                and attempt < self._max_retries
                            ):
                                should_retry = True
                            else:
                                self._record_usage(
                                    stream=True,
                                    start=start,
                                    ok=False,
                                    error_code=f"http_{response.status_code}",
                                )
                                raise LLMError(
                                    f"Anthropic 返回 {response.status_code}：{body_text}"
                                )
                        else:
                            for raw_line in response.iter_lines():
                                line = raw_line.strip()
                                if not line or not line.startswith("data:"):
                                    continue
                                data_str = line[5:].strip()
                                try:
                                    event = json.loads(data_str)
                                except ValueError as exc:
                                    self._record_usage(
                                        stream=True,
                                        start=start,
                                        ok=False,
                                        ttft_ms=ttft_ms,
                                        error_code="malformed_sse",
                                    )
                                    raise LLMError("Anthropic 流式返回格式不符合预期") from exc

                                event_type = event.get("type")
                                if event_type == "error":
                                    err_msg = (event.get("error") or {}).get("message", "未知错误")
                                    self._record_usage(
                                        stream=True,
                                        start=start,
                                        ok=False,
                                        ttft_ms=ttft_ms,
                                        error_code="stream_error",
                                    )
                                    raise LLMError(f"Anthropic 流式报错：{err_msg}")
                                if event_type == "message_start":
                                    msg_usage = (event.get("message") or {}).get("usage")
                                    if isinstance(msg_usage, dict) and isinstance(
                                        msg_usage.get("input_tokens"), int
                                    ):
                                        prompt_tokens = msg_usage["input_tokens"]
                                elif event_type == "message_delta":
                                    delta_usage = event.get("usage")
                                    if isinstance(delta_usage, dict) and isinstance(
                                        delta_usage.get("output_tokens"), int
                                    ):
                                        completion_tokens = delta_usage["output_tokens"]
                                elif event_type == "content_block_delta":
                                    delta = event.get("delta") or {}
                                    if delta.get("type") == "text_delta":
                                        text = delta.get("text")
                                        if isinstance(text, str) and text:
                                            if not emitted_any:
                                                emitted_any = True
                                                ttft_ms = (time.perf_counter() - start) * 1000
                                            yield text
                finally:
                    if owned_client is not None:
                        owned_client.close()
            except httpx.HTTPError as exc:
                retryable = (
                    not emitted_any
                    and isinstance(exc, (httpx.TimeoutException, httpx.ConnectError))
                    and attempt < self._max_retries
                )
                if retryable:
                    time.sleep(compute_backoff_seconds(attempt, self._retry_base_delay))
                    continue
                self._record_usage(
                    stream=True,
                    start=start,
                    ok=False,
                    ttft_ms=ttft_ms,
                    error_code="http_error",
                )
                raise LLMError(f"流式调用 Anthropic 失败：{exc}") from exc

            if should_retry:
                time.sleep(compute_backoff_seconds(attempt, self._retry_base_delay))
                continue

            if not emitted_any:
                self._record_usage(stream=True, start=start, ok=False, error_code="empty_content")
                raise LLMError("Anthropic 返回了空内容")

            self._record_usage(
                stream=True,
                start=start,
                ok=True,
                ttft_ms=ttft_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )
            return
