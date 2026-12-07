"""测试用确定性嵌入。

把中文关键词映射到 4 个概念维度，让「睡不着」和「失眠」落到同一维，
从而证明检索走的是向量距离，而不是字符串包含。
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from app.llm.errors import LLMError
from app.rag.store import SearchHit

_CONCEPTS = (
    ("睡", "失眠", "睡不着", "作息", "熬夜", "困"),
    ("焦虑", "紧张", "担心", "害怕", "社交", "恐慌"),
    ("低落", "抑郁", "难过", "情绪", "兴趣", "动力"),
)


class FakeEmbedder:
    model_name = "fake:concept-4d"
    dim = 4

    def _vector(self, text: str) -> list[float]:
        values = [float(sum(word in text for word in words)) for words in _CONCEPTS]
        values.append(0.1 if any(values) else 1.0)
        norm = math.sqrt(sum(value * value for value in values))
        return [value / norm for value in values]

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


class OtherEmbedder(FakeEmbedder):
    model_name = "fake:other-model"


class FailingEmbedder(FakeEmbedder):
    model_name = "fake:failing"

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        from app.rag.errors import EmbeddingError

        raise EmbeddingError("测试用：向量化失败")


def make_hit(
    *,
    chunk_id: str = "chunk-1",
    text: str = "保持规律作息，睡前减少屏幕使用。",
    score: float = 0.8,
    source: str = "sleep.md",
    title: str = "睡眠与失眠",
    section: str = "改善方法",
    chunk_index: int = 0,
    section_index: int = 0,
) -> SearchHit:
    return SearchHit(
        chunk_id=chunk_id,
        text=text,
        score=score,
        source=source,
        title=title,
        section=section,
        chunk_index=chunk_index,
        section_index=section_index,
    )


class FakeLLMClient:
    def __init__(self, reply: str = "根据资料 [1]，可以先试试规律作息。") -> None:
        self.reply = reply
        self.calls: list[list[dict[str, str]]] = []

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> str:
        self.calls.append(messages)
        return self.reply

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ):
        self.calls.append(messages)
        for idx in range(0, len(self.reply), 6):
            yield self.reply[idx : idx + 6]


class FailingLLMClient:
    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ) -> str:
        raise LLMError("测试用：模型调用失败")

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.3,
    ):
        raise LLMError("测试用：模型调用失败")
        yield  # pragma: no cover


class FakeKnowledgeService:
    def __init__(self, hits: Sequence[SearchHit] | None = None) -> None:
        self.hits = list(hits or [])
        self.queries: list[tuple[str, int]] = []

    def retrieve(self, query: str, top_k: int = 4) -> list[SearchHit]:
        self.queries.append((query, top_k))
        return self.hits[:top_k]
