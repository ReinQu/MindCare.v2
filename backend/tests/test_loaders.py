from pathlib import Path

import pytest

from app.rag.errors import KnowledgeReadError, KnowledgeSourceMissingError
from app.rag.loaders import load_documents, register_loader


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_load_documents_sorts_by_relative_path(tmp_path: Path) -> None:
    write(tmp_path / "b.md", "# B\n\n## 小节\n\n内容")
    write(tmp_path / "a.txt", "纯文本内容")
    write(tmp_path / "nested" / "c.markdown", "# C\n")

    documents = load_documents(tmp_path)

    assert [doc.source for doc in documents] == ["a.txt", "b.md", "nested/c.markdown"]
    assert documents[0].format == "text"
    assert documents[1].format == "markdown"


def test_load_documents_skips_meta_and_unknown_files(tmp_path: Path) -> None:
    write(tmp_path / "article.md", "# 文章\n\n正文")
    write(tmp_path / "README.md", "# 说明")
    write(tmp_path / "ATTRIBUTION.md", "# 来源")
    write(tmp_path / "_draft.md", "# 草稿")
    write(tmp_path / ".hidden.md", "# 隐藏")
    write(tmp_path / "data.json", "{}")

    documents = load_documents(tmp_path)

    assert [doc.source for doc in documents] == ["article.md"]


def test_load_documents_missing_root_raises(tmp_path: Path) -> None:
    with pytest.raises(KnowledgeSourceMissingError, match="知识库目录不存在"):
        load_documents(tmp_path / "missing")


def test_register_loader_adds_extension(tmp_path: Path) -> None:
    write(tmp_path / "note.fake", "假格式内容")
    register_loader(".fake", lambda path: path.read_text(encoding="utf-8"), format="text")

    documents = load_documents(tmp_path)

    assert [doc.source for doc in documents] == ["note.fake"]
    assert documents[0].text == "假格式内容"


def test_load_document_without_loader_raises(tmp_path: Path) -> None:
    path = tmp_path / "data.json"
    write(path, "{}")

    with pytest.raises(KnowledgeReadError, match="不支持"):
        from app.rag.loaders import load_document

        load_document(path, tmp_path)
