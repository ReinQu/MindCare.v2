"""本地中文嵌入。

用 fastembed（ONNX）而不是 sentence-transformers，避免安装几个 GB 的 PyTorch。
模型只在第一次真正需要时加载，测试可以注入 FakeEmbedder 完全绕开下载。
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from typing import Protocol

from app.config import Settings
from app.rag.errors import EmbeddingConfigError, EmbeddingError


class Embedder(Protocol):
    model_name: str
    dim: int

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedEmbedder:
    def __init__(self, model_name: str, *, cache_dir: str | None = None) -> None:
        self.model_name = model_name
        self._cache_dir = cache_dir
        self._model = None
        self._dim: int | None = None
        # FastAPI 的同步路由跑在线程池里；模型加载和 ONNX 推理都串行化，
        # 避免多线程第一次请求时重复加载或并发调用同一个 session。
        self._lock = threading.RLock()

    @property
    def dim(self) -> int:
        if self._dim is None:
            self._ensure_model()
        assert self._dim is not None
        return self._dim

    def _ensure_model(self):
        if self._model is not None:
            return self._model

        with self._lock:
            if self._model is not None:
                return self._model

            try:
                from fastembed import TextEmbedding
            except ImportError as exc:  # pragma: no cover - 依赖缺失时才走到
                raise EmbeddingError("fastembed 未安装，请先安装 requirements.txt 中的依赖") from exc

            try:
                model = TextEmbedding(
                    model_name=self.model_name,
                    cache_dir=self._cache_dir,
                    lazy_load=False,
                )
            except Exception as exc:
                raise EmbeddingError(
                    f"嵌入模型加载失败：{self.model_name}。首次运行需要下载约 90MB，"
                    "网络受限时可设置 HF_ENDPOINT=https://hf-mirror.com"
                ) from exc

            self._model = model
            self._dim = int(model.embedding_size)
            return model

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        items = list(texts)
        if not items:
            return []

        model = self._ensure_model()
        with self._lock:
            try:
                vectors = list(model.embed(items))
            except Exception as exc:
                raise EmbeddingError(f"文本向量化失败：{exc}") from exc

        if len(vectors) != len(items):
            raise EmbeddingError(f"向量数量不一致：输入 {len(items)} 条，返回 {len(vectors)} 条")

        result: list[list[float]] = []
        for vector in vectors:
            values = vector.tolist() if hasattr(vector, "tolist") else list(vector)
            if len(values) != self.dim:
                raise EmbeddingError(f"向量维度不一致：期望 {self.dim}，实际 {len(values)}")
            result.append([float(value) for value in values])
        return result

    def embed_query(self, text: str) -> list[float]:
        vectors = self.embed_documents([text])
        return vectors[0]


def build_embedder(settings: Settings) -> Embedder:
    if settings.embedding_provider != "local":
        raise EmbeddingConfigError(
            "M4 暂只支持 EMBEDDING_PROVIDER=local，"
            f"当前为 {settings.embedding_provider!r}；请修改 .env 或 .env.example 中的配置"
        )
    return FastEmbedEmbedder(settings.embedding_model)
