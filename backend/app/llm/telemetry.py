"""不含正文内容的 LLM 调用可观测性（内存环形缓冲）。

只记录延迟、token 与成败元数据，严禁写入用户提问或模型回答，
避免隐私数据落盘或泄露到调试接口。
"""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class UsageRecord:
    timestamp: str
    provider: str
    model: str
    stream: bool
    ttft_ms: float | None
    total_ms: float
    prompt_tokens: int | None
    completion_tokens: int | None
    ok: bool
    error_code: str | None = None


class UsageTelemetry:
    def __init__(self, maxlen: int = 20) -> None:
        self._records: deque[UsageRecord] = deque(maxlen=maxlen)
        self._lock = threading.Lock()

    def record(
        self,
        *,
        provider: str,
        model: str,
        stream: bool,
        total_ms: float,
        ok: bool,
        ttft_ms: float | None = None,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        error_code: str | None = None,
    ) -> UsageRecord:
        item = UsageRecord(
            timestamp=datetime.now(timezone.utc).isoformat(),
            provider=provider,
            model=model,
            stream=stream,
            ttft_ms=round(ttft_ms, 1) if ttft_ms is not None else None,
            total_ms=round(total_ms, 1),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            ok=ok,
            error_code=error_code,
        )
        with self._lock:
            self._records.append(item)
        return item

    def recent(self) -> list[UsageRecord]:
        with self._lock:
            return list(reversed(self._records))

    def clear(self) -> None:
        with self._lock:
            self._records.clear()


_default_telemetry = UsageTelemetry(maxlen=20)


def get_usage_telemetry() -> UsageTelemetry:
    return _default_telemetry
