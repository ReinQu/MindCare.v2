"""Chroma 向量库的读写。

设计上由我们自己算向量，再显式传给 Chroma：
- 测试可以注入确定性 FakeEmbedder，不用下载模型；
- 不依赖 Chroma 不同版本的 EmbeddingFunction 协议；
- 「向量怎么来」在代码里一眼可见，方便学习。
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.config import Settings
from app.rag.chunking import Chunk, to_metadata
from app.rag.embedder import Embedder, build_embedder
from app.rag.errors import (
    EmbeddingError,
    KnowledgeEmptyError,
    KnowledgeIndexMismatchError,
    KnowledgeIndexMissingError,
)

COLLECTION_NAME = "mindcare_knowledge"
EMBED_BATCH_SIZE = 32
ADD_BATCH_SIZE = 64


@dataclass(frozen=True)
class SearchHit:
    chunk_id: str
    text: str
    score: float
    source: str
    title: str
    section: str
    chunk_index: int
    section_index: int = 0


def create_chroma_client(path: str):
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    return chromadb.PersistentClient(
        path=path,
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def _is_not_found_error(exc: Exception) -> bool:
    try:
        from chromadb.errors import NotFoundError
    except Exception:  # pragma: no cover - 兼容不同 Chroma 版本
        return isinstance(exc, ValueError)
    return isinstance(exc, (NotFoundError, ValueError))


class KnowledgeStore:
    def __init__(
        self,
        client: Any,
        embedder: Embedder,
        *,
        collection_name: str = COLLECTION_NAME,
    ) -> None:
        self._client = client
        self._embedder = embedder
        self._collection_name = collection_name
        self._query_lock = threading.Lock()

    @property
    def collection_name(self) -> str:
        return self._collection_name

    @property
    def embedder(self) -> Embedder:
        return self._embedder

    def close(self) -> None:
        close = getattr(self._client, "close", None)
        if callable(close):
            close()

    def count(self) -> int:
        try:
            return int(self._get_collection().count())
        except KnowledgeIndexMissingError:
            return 0

    def rebuild(self, chunks: Sequence[Chunk]) -> int:
        items = list(chunks)
        if not items:
            raise KnowledgeEmptyError("知识库为空：没有可入库的切块")

        # 先算完所有向量再动旧索引；模型失败时旧索引保持可用。
        texts = [chunk.embedding_text for chunk in items]
        vectors: list[list[float]] = []
        for start in range(0, len(texts), EMBED_BATCH_SIZE):
            vectors.extend(self._embedder.embed_documents(texts[start : start + EMBED_BATCH_SIZE]))
        if len(vectors) != len(items):
            raise EmbeddingError(f"向量数量不一致：切块 {len(items)} 个，向量 {len(vectors)} 个")

        self._drop_collection(self._collection_name)
        collection = self._create_collection(self._collection_name)

        try:
            for start in range(0, len(items), ADD_BATCH_SIZE):
                batch = items[start : start + ADD_BATCH_SIZE]
                collection.add(
                    ids=[chunk.id for chunk in batch],
                    embeddings=vectors[start : start + ADD_BATCH_SIZE],
                    documents=[chunk.text for chunk in batch],
                    metadatas=[to_metadata(chunk) for chunk in batch],
                )
        except Exception:
            # 写到一半失败时不要留下一个残缺索引。
            self._drop_collection(self._collection_name)
            raise
        return len(items)

    def search(self, query: str, top_k: int = 4) -> list[SearchHit]:
        text = query.strip()
        if not text:
            raise ValueError("查询内容不能为空")
        if top_k < 1:
            raise ValueError("top_k 必须大于 0")

        # 模型推理可能较慢，放在 Chroma 锁外，避免阻塞其它查询。
        vector = self._embedder.embed_query(text)

        with self._query_lock:
            collection = self._get_collection()
            count = collection.count()
            if count == 0:
                raise KnowledgeIndexMissingError(
                    "知识库为空，请先运行入库脚本：python -m app.rag.ingest"
                )
            result = collection.query(
                query_embeddings=[vector],
                n_results=min(top_k, count),
                include=["documents", "metadatas", "distances"],
            )

        ids = result["ids"][0]
        documents = result["documents"][0]
        metadatas = result["metadatas"][0]
        distances = result["distances"][0]

        hits: list[SearchHit] = []
        for chunk_id, document, metadata, distance in zip(ids, documents, metadatas, distances):
            meta = metadata or {}
            hits.append(
                SearchHit(
                    chunk_id=str(chunk_id),
                    text=document or "",
                    score=max(-1.0, min(1.0, 1.0 - float(distance))),
                    source=str(meta.get("source", "")),
                    title=str(meta.get("title", "")),
                    section=str(meta.get("section", "")),
                    chunk_index=int(meta.get("chunk_index", 0)),
                    section_index=int(meta.get("section_index", 0)),
                )
            )
        hits.sort(key=lambda hit: hit.score, reverse=True)
        return hits

    def _get_collection(self):
        try:
            collection = self._client.get_collection(self._collection_name)
        except Exception as exc:
            if _is_not_found_error(exc):
                raise KnowledgeIndexMissingError(
                    "知识库索引不存在，请先运行入库脚本：python -m app.rag.ingest"
                ) from exc
            raise

        self._check_embedding_compatibility(collection)
        return collection

    def _check_embedding_compatibility(self, collection: Any) -> None:
        metadata = collection.metadata or {}
        indexed_model = metadata.get("embedding_model")
        indexed_dim = metadata.get("embedding_dim")
        if indexed_model is not None and indexed_model != self._embedder.model_name:
            raise KnowledgeIndexMismatchError(
                "知识库索引与当前嵌入模型不一致，请重新运行入库脚本"
            )
        if indexed_dim is not None and int(indexed_dim) != self._embedder.dim:
            raise KnowledgeIndexMismatchError(
                "知识库索引与当前嵌入维度不一致，请重新运行入库脚本"
            )

    def _create_collection(self, name: str):
        return self._client.create_collection(
            name=name,
            configuration={"hnsw": {"space": "cosine"}},
            metadata={
                "schema_version": 1,
                "embedding_model": self._embedder.model_name,
                "embedding_dim": self._embedder.dim,
            },
        )

    def _drop_collection(self, name: str) -> None:
        try:
            self._client.delete_collection(name)
        except Exception as exc:
            if _is_not_found_error(exc):
                return
            raise


def build_store(settings: Settings, embedder: Embedder | None = None) -> KnowledgeStore:
    return KnowledgeStore(
        client=create_chroma_client(settings.chroma_dir),
        embedder=embedder or build_embedder(settings),
    )
