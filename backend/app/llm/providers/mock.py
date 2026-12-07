"""离线 Mock 客户端：支持同步与按切片流式输出，用于离线测试与零 Key 演示。"""

from __future__ import annotations

import time
from collections.abc import Iterator

from app.llm.telemetry import UsageTelemetry, get_usage_telemetry


class MockLLMClient:
    """离线模式：不联网，返回固定文本，方便测试和前端联调。"""

    def __init__(
        self,
        reply: str = "（Mock）根据资料 [1]，可以先从最小的一步开始。",
        *,
        chunk_size: int = 10,
        model: str = "mock-v2",
        telemetry: UsageTelemetry | None = None,
    ) -> None:
        self.reply = reply
        self.chunk_size = max(1, chunk_size)
        self.model = model
        self._telemetry = telemetry or get_usage_telemetry()
        self.calls: list[list[dict[str, str]]] = []

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> str:
        start = time.perf_counter()
        self.calls.append(messages)
        elapsed_ms = (time.perf_counter() - start) * 1000
        self._telemetry.record(
            provider="mock",
            model=self.model,
            stream=False,
            ttft_ms=elapsed_ms,
            total_ms=elapsed_ms,
            ok=True,
        )
        return self.reply

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> Iterator[str]:
        start = time.perf_counter()
        self.calls.append(messages)
        ttft_ms: float | None = None
        for idx in range(0, len(self.reply), self.chunk_size):
            chunk = self.reply[idx : idx + self.chunk_size]
            if ttft_ms is None:
                ttft_ms = (time.perf_counter() - start) * 1000
            yield chunk
        total_ms = (time.perf_counter() - start) * 1000
        self._telemetry.record(
            provider="mock",
            model=self.model,
            stream=True,
            ttft_ms=ttft_ms if ttft_ms is not None else total_ms,
            total_ms=total_ms,
            ok=True,
        )
