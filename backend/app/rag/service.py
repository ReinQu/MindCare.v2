"""FastAPI 依赖：把 KnowledgeStore 懒加载成进程级单例。

第一次检索时才创建 Chroma 客户端并加载嵌入模型；应用启动本身不变慢。
"""

from __future__ import annotations

import threading

from app.config import get_settings
from app.rag.store import KnowledgeStore, SearchHit, build_store

_store: KnowledgeStore | None = None
_store_lock = threading.Lock()


class KnowledgeService:
    def __init__(self, store: KnowledgeStore) -> None:
        self._store = store

    def retrieve(self, query: str, top_k: int = 4) -> list[SearchHit]:
        return self._store.search(query, top_k=top_k)


def get_knowledge_store() -> KnowledgeStore:
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = build_store(get_settings())
    return _store


def get_knowledge_service() -> KnowledgeService:
    return KnowledgeService(get_knowledge_store())
