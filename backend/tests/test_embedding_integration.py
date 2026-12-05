"""可选的真实模型语义测试。

默认跳过：`pytest -q` 不应下载模型或依赖网络。
手动运行：

    export SSL_CERT_FILE=$(python -c "import certifi; print(certifi.where())")
    RUN_EMBEDDING_TESTS=1 pytest -q tests/test_embedding_integration.py
"""

import os
from pathlib import Path

import pytest

from app.rag.chunking import chunk_document
from app.rag.embedder import FastEmbedEmbedder
from app.rag.loaders import LoadedDocument
from app.rag.store import KnowledgeStore, create_chroma_client

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_EMBEDDING_TESTS") != "1",
    reason="需要下载并加载真实嵌入模型，默认跳过",
)


def test_real_embedding_maps_synonyms_to_same_topic(tmp_path: Path) -> None:
    documents = [
        LoadedDocument(
            "sleep.md",
            "# 睡眠与失眠\n\n## 改善方法\n\n保持规律作息，睡前减少屏幕使用，避免咖啡因。",
            "markdown",
        ),
        LoadedDocument(
            "anxiety.md",
            "# 社交焦虑\n\n## 改善方法\n\n从小的社交场景开始练习，配合缓慢呼吸。",
            "markdown",
        ),
    ]
    chunks = [chunk for document in documents for chunk in chunk_document(document)]

    store = KnowledgeStore(
        create_chroma_client(str(tmp_path / "chroma")),
        FastEmbedEmbedder("BAAI/bge-small-zh-v1.5"),
    )
    try:
        store.rebuild(chunks)

        assert store.search("晚上翻来覆去睡不着", top_k=1)[0].source == "sleep.md"
        assert store.search("和人打交道前特别紧张", top_k=1)[0].source == "anxiety.md"
    finally:
        store.close()
