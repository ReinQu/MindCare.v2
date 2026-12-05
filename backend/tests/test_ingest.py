from pathlib import Path

import pytest

from app.rag.errors import KnowledgeEmptyError, KnowledgeSourceMissingError
from app.rag.ingest import collect_chunks, ingest_directory, main
from app.rag.store import KnowledgeStore, create_chroma_client

from tests.fakes import FakeEmbedder


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_store(tmp_path: Path) -> KnowledgeStore:
    return KnowledgeStore(
        create_chroma_client(str(tmp_path / "chroma")),
        FakeEmbedder(),
    )


def test_ingest_directory_writes_all_supported_documents(tmp_path: Path) -> None:
    knowledge = tmp_path / "knowledge"
    write(knowledge / "sleep.md", "# 睡眠\n\n## 方法\n\n保持规律作息。")
    write(knowledge / "note.txt", "这是一段纯文本。")
    store = make_store(tmp_path)
    try:
        result = ingest_directory(knowledge, store)

        assert result.documents == 2
        assert result.chunks == store.count()
        assert result.collection == store.collection_name
    finally:
        store.close()


def test_ingest_empty_directory_raises(tmp_path: Path) -> None:
    knowledge = tmp_path / "knowledge"
    knowledge.mkdir()
    store = make_store(tmp_path)
    try:
        with pytest.raises(KnowledgeEmptyError):
            ingest_directory(knowledge, store)
    finally:
        store.close()


def test_ingest_is_idempotent(tmp_path: Path) -> None:
    knowledge = tmp_path / "knowledge"
    write(knowledge / "sleep.md", "# 睡眠\n\n## 方法\n\n保持规律作息。")
    store = make_store(tmp_path)
    try:
        ingest_directory(knowledge, store)
        collection = store._client.get_collection(store.collection_name)
        first_ids = sorted(collection.get(include=[])["ids"])

        ingest_directory(knowledge, store)

        collection = store._client.get_collection(store.collection_name)
        second_ids = sorted(collection.get(include=[])["ids"])
        assert second_ids == first_ids
    finally:
        store.close()


def test_ingest_ignores_unsupported_extensions(tmp_path: Path) -> None:
    knowledge = tmp_path / "knowledge"
    write(knowledge / "article.md", "# 文章\n\n## 小节\n\n正文")
    write(knowledge / "data.json", "{}")
    store = make_store(tmp_path)
    try:
        result = ingest_directory(knowledge, store)

        assert result.documents == 1
    finally:
        store.close()


def test_collect_chunks_missing_directory_raises(tmp_path: Path) -> None:
    with pytest.raises(KnowledgeSourceMissingError):
        collect_chunks(tmp_path / "missing")


def test_dry_run_does_not_require_chroma_or_model(tmp_path: Path, capsys) -> None:
    knowledge = tmp_path / "knowledge"
    write(knowledge / "sleep.md", "# 睡眠\n\n## 方法\n\n保持规律作息。")

    exit_code = main(["--knowledge-dir", str(knowledge), "--dry-run"])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "1 个文档" in output
    assert "dry-run" in output
