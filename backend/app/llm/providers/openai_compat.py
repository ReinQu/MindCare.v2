"""OpenAI 兼容协议客户端（覆盖 DeepSeek / OpenAI / 百炼 / Ollama /v1）。"""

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


class OpenAICompatClient:
    """用 httpx 直连 /chat/completions，同时支持同步 complete 与 SSE stream。"""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float = 60.0,
        http_client: httpx.Client | None = None,
        requires_key: bool = True,
        provider_id: str = "openai",
        max_retries: int = 1,
        retry_base_delay: float = 0.4,
        telemetry: UsageTelemetry | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._http_client = http_client
        self._requires_key = requires_key
        self._provider_id = provider_id
        self._max_retries = max(0, max_retries)
        self._retry_base_delay = retry_base_delay
        self._telemetry = telemetry or get_usage_telemetry()

    def _build_headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _ensure_ready(self) -> None:
        drop_missing_ssl_cert_env()
        if self._requires_key and not self._api_key:
            raise LLMConfigError(
                "LLM_API_KEY 未配置。请在设置页或 backend/.env 中填入 API key，"
                "或切换为 mock / ollama。"
            )
        if not self._base_url:
            raise LLMConfigError("LLM_BASE_URL 未配置。")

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
            provider=self._provider_id,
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
        url = f"{self._base_url}/chat/completions"
        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
        }
        headers = self._build_headers()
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
                raise LLMError(f"调用模型失败：{exc}") from exc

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
                raise LLMError(f"模型返回 {response.status_code}：{response.text[:200]}")
            break

        assert response is not None
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            self._record_usage(stream=False, start=start, ok=False, error_code="malformed_json")
            raise LLMError("模型返回格式不符合预期") from exc

        if not isinstance(content, str) or not content.strip():
            self._record_usage(stream=False, start=start, ok=False, error_code="empty_content")
            raise LLMError("模型返回了空内容")

        usage = data.get("usage") if isinstance(data, dict) else None
        prompt_tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
        completion_tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
        elapsed_ms = (time.perf_counter() - start) * 1000
        self._record_usage(
            stream=False,
            start=start,
            ok=True,
            ttft_ms=elapsed_ms,
            prompt_tokens=prompt_tokens if isinstance(prompt_tokens, int) else None,
            completion_tokens=completion_tokens if isinstance(completion_tokens, int) else None,
        )
        return content.strip()

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> Iterator[str]:
        self._ensure_ready()
        url = f"{self._base_url}/chat/completions"
        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        headers = self._build_headers()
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
                                    f"模型返回 {response.status_code}：{body_text}"
                                )
                        else:
                            for raw_line in response.iter_lines():
                                line = raw_line.strip()
                                if not line or line.startswith(":"):
                                    continue
                                if not line.startswith("data:"):
                                    continue
                                data_str = line[5:].strip()
                                if data_str == "[DONE]":
                                    break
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
                                    raise LLMError("流式返回格式不符合预期") from exc

                                usage = event.get("usage")
                                if isinstance(usage, dict):
                                    if isinstance(usage.get("prompt_tokens"), int):
                                        prompt_tokens = usage["prompt_tokens"]
                                    if isinstance(usage.get("completion_tokens"), int):
                                        completion_tokens = usage["completion_tokens"]

                                choices = event.get("choices") or []
                                if not choices:
                                    continue
                                delta = choices[0].get("delta") or {}
                                text = delta.get("content")
                                if isinstance(text, str) and text:
                                    if not emitted_any:
                                        emitted_any = True
                                        ttft_ms = (time.perf_counter() - start) * 1000
                                    yield text
                finally:
                    if owned_client is not None:
                        owned_client.close()
            except httpx.HTTPError as exc:
                # 一旦已经向调用方吐出部分 token，绝不重试，避免画面重复拼接内容。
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
                raise LLMError(f"流式调用模型失败：{exc}") from exc

            if should_retry:
                time.sleep(compute_backoff_seconds(attempt, self._retry_base_delay))
                continue

            if not emitted_any:
                self._record_usage(stream=True, start=start, ok=False, error_code="empty_content")
                raise LLMError("模型返回了空内容")

            self._record_usage(
                stream=True,
                start=start,
                ok=True,
                ttft_ms=ttft_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )
            return
