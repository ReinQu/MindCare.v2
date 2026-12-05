from pathlib import Path

import pytest

from app.rag.chunking import chunk_document
from app.rag.errors import (
    EmbeddingError,
    KnowledgeEmptyError,
    KnowledgeIndexMismatchError,
    KnowledgeIndexMissingError,
)
from app.rag.loaders import LoadedDocument
from app.rag.store import KnowledgeStore, create_chroma_client

from tests.fakes import FailingEmbedder, FakeEmbedder, OtherEmbedder

SLEEP = """# 睡眠与失眠

## 常见表现

晚上翻来覆去睡不着，白天很困。

## 改善方法

保持规律作息，睡前减少屏幕使用。
"""

ANXIETY = """# 社交焦虑

## 常见表现

和人打交道前特别紧张，担心别人怎么看自己。

## 改善方法

从小的社交场景开始，慢慢练习。
"""


def make_store(tmp_path: Path) -> KnowledgeStore:
    client = create_chroma_client(str(tmp_path / "chroma"))
    return KnowledgeStore(client, FakeEmbedder())


def chunks_for(source: str, text: str):
    return chunk_document(LoadedDocument(source=source, text=text, format="markdown"))


def test_rebuild_and_search_semantic_neighbor(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        chunks = chunks_for("sleep.md", SLEEP) + chunks_for("anxiety.md", ANXIETY)
        assert store.rebuild(chunks) == len(chunks)

        hits = store.search("晚上睡不着怎么办", top_k=3)

        assert hits
        assert hits[0].source == "sleep.md"
        assert hits[0].score >= hits[-1].score
    finally:
        store.close()


def test_search_finds_anxiety_document(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        store.rebuild(chunks_for("sleep.md", SLEEP) + chunks_for("anxiety.md", ANXIETY))

        hits = store.search("和人打交道前很紧张", top_k=2)

        assert hits[0].source == "anxiety.md"
    finally:
        store.close()


def test_top_k_limits_results(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        chunks = chunks_for("sleep.md", SLEEP) + chunks_for("anxiety.md", ANXIETY)
        store.rebuild(chunks)

        assert len(store.search("睡不着", top_k=1)) == 1
        assert len(store.search("睡不着", top_k=10)) == len(chunks)
    finally:
        store.close()


def test_rebuild_is_idempotent(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        chunks = chunks_for("sleep.md", SLEEP)
        store.rebuild(chunks)
        collection = store._client.get_collection(store.collection_name)
        first_ids = sorted(collection.get(include=[])["ids"])
        first_count = store.count()

        store.rebuild(chunks)

        # 重建会删除并新建 collection，旧句柄不能跨重建复用。
        collection = store._client.get_collection(store.collection_name)
        second_ids = sorted(collection.get(include=[])["ids"])
        assert store.count() == first_count
        assert second_ids == first_ids
    finally:
        store.close()


def test_rebuild_replaces_old_data(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        store.rebuild(chunks_for("sleep.md", SLEEP))
        store.rebuild(chunks_for("anxiety.md", ANXIETY))

        hits = store.search("紧张", top_k=5)

        assert {hit.source for hit in hits} == {"anxiety.md"}
    finally:
        store.close()


def test_empty_rebuild_raises(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        with pytest.raises(KnowledgeEmptyError):
            store.rebuild([])
    finally:
        store.close()


def test_missing_index_raises(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        with pytest.raises(KnowledgeIndexMissingError, match="入库脚本"):
            store.search("睡不着")
    finally:
        store.close()


def test_metadata_has_no_absolute_path(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        store.rebuild(chunks_for("guides/sleep.md", SLEEP))
        hits = store.search("睡不着", top_k=1)

        assert hits[0].source == "guides/sleep.md"
        assert not Path(hits[0].source).is_absolute()
    finally:
        store.close()


def test_embedding_failure_keeps_old_index(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        store.rebuild(chunks_for("sleep.md", SLEEP))
        failing = KnowledgeStore(store._client, FailingEmbedder())

        with pytest.raises(EmbeddingError):
            failing.rebuild(chunks_for("anxiety.md", ANXIETY))

        # 向量是在删除旧索引之前算的，所以失败后旧数据仍然可查。
        hits = store.search("睡不着", top_k=1)
        assert hits[0].source == "sleep.md"
    finally:
        store.close()


def test_embedding_model_mismatch_raises(tmp_path: Path) -> None:
    store = make_store(tmp_path)
    try:
        store.rebuild(chunks_for("sleep.md", SLEEP))
        other = KnowledgeStore(store._client, OtherEmbedder())

        with pytest.raises(KnowledgeIndexMismatchError, match="嵌入模型不一致"):
            other.search("睡不着")
    finally:
        store.close()
