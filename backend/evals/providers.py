"""评测的真实服务构造与真实性守卫。

刻意不走 `build_llm_client`：即使 backend/.env 里是 `LLM_PROVIDER=mock`，
评测也必须显式指定 deepseek/openai 并提供 key，避免把 mock 结果当成真实评测。
"""

from __future__ import annotations

import re
import time

from app.config import Settings
from app.llm.client import OpenAICompatClient
from app.llm.errors import LLMConfigError, LLMError
from app.rag.embedder import FastEmbedEmbedder, build_embedder
from app.rag.errors import KnowledgeError
from app.rag.service import KnowledgeService
from app.rag.store import KnowledgeStore, build_store


class ProviderConfigError(RuntimeError):
    pass


class RetryingLLMClient:
    def __init__(self, inner: OpenAICompatClient, *, retries: int = 2) -> None:
        self.inner = inner
        self.retries = max(0, retries)

    def complete(self, messages: list[dict[str, str]], *, temperature: float = 0.3) -> str:
        last_error: LLMError | None = None
        for attempt in range(self.retries + 1):
            try:
                return self.inner.complete(messages, temperature=temperature)
            except LLMError as exc:
                last_error = exc
                if attempt >= self.retries or not _retryable(str(exc)):
                    raise
                time.sleep(min(2**attempt, 8))
        raise last_error or LLMError("模型调用失败")


def _retryable(message: str) -> bool:
    status = re.search(r"模型返回 (\d{3})", message)
    if status:
        return status.group(1) == "429" or status.group(1).startswith("5")
    # 网络超时/连接失败、空响应和格式异常可以重试；配置问题不重试。
    return any(
        marker in message
        for marker in ("调用模型失败", "空内容", "格式不符合预期")
    )


def _require_real_llm(settings: Settings, provider: str) -> None:
    if provider not in {"deepseek", "openai"}:
        raise ProviderConfigError(
            f"评测只允许真实 provider：deepseek/openai，收到 {provider!r}"
        )
    if not settings.llm_api_key.strip():
        raise ProviderConfigError(
            "LLM_API_KEY 为空。请在 backend/.env 填入真实 key；评测不会使用 mock。"
        )


def build_real_knowledge(settings: Settings) -> tuple[KnowledgeService, KnowledgeStore]:
    if settings.embedding_provider.strip().lower() != "local":
        raise ProviderConfigError("评测需要 EMBEDDING_PROVIDER=local（真实本地嵌入）")

    try:
        embedder = build_embedder(settings)
        if not isinstance(embedder, FastEmbedEmbedder):
            raise ProviderConfigError("评测需要 FastEmbedEmbedder，不能是测试假嵌入")
        store = build_store(settings, embedder=embedder)
        count = store.count()
    except KnowledgeError as exc:
        raise ProviderConfigError(f"知识库索引不可用：{exc}") from exc

    if count == 0:
        store.close()
        raise ProviderConfigError(
            "知识库索引为空。请先运行：python -m app.rag.ingest"
        )
    return KnowledgeService(store), store


def build_real_services(
    settings: Settings,
    *,
    provider: str = "deepseek",
    retries: int = 2,
) -> tuple[KnowledgeService, RetryingLLMClient, KnowledgeStore]:
    provider = provider.strip().lower()
    _require_real_llm(settings, provider)
    knowledge, store = build_real_knowledge(settings)
    client = OpenAICompatClient(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model=settings.llm_model,
        timeout=settings.llm_timeout_seconds,
    )
    return knowledge, RetryingLLMClient(client, retries=retries), store


def build_judge_client(
    settings: Settings,
    *,
    provider: str = "deepseek",
    model: str | None = None,
) -> OpenAICompatClient:
    provider = provider.strip().lower()
    _require_real_llm(settings, provider)
    try:
        return OpenAICompatClient(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=model or settings.llm_model,
            timeout=settings.llm_timeout_seconds,
        )
    except LLMConfigError as exc:
        raise ProviderConfigError(str(exc)) from exc
