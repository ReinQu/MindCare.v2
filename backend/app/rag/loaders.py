"""扫描知识库目录并把文件读成纯文本。

M4 只内置 .md/.markdown/.txt。PDF/网页以后通过 register_loader 接入，
这样切块、入库和检索都不需要改。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app.rag.errors import KnowledgeReadError, KnowledgeSourceMissingError

DocumentFormat = Literal["markdown", "text"]

# 知识库根目录里的说明文件不参与入库。
_META_FILENAMES = {
    "readme.md",
    "attribution.md",
    "license.md",
    "license-cc-by-nc-sa-4.0.txt",
}

_LOADERS: dict[str, tuple[Callable[[Path], str], DocumentFormat]] = {
    ".md": (lambda path: path.read_text(encoding="utf-8"), "markdown"),
    ".markdown": (lambda path: path.read_text(encoding="utf-8"), "markdown"),
    ".txt": (lambda path: path.read_text(encoding="utf-8"), "text"),
}


@dataclass(frozen=True)
class LoadedDocument:
    source: str
    text: str
    format: DocumentFormat
    title: str | None = None


def register_loader(
    suffix: str,
    reader: Callable[[Path], str],
    *,
    format: DocumentFormat = "text",
) -> None:
    """注册一个扩展名读取器，返回纯文本即可。"""
    normalized = suffix.lower()
    if not normalized.startswith("."):
        normalized = f".{normalized}"
    _LOADERS[normalized] = (reader, format)


def load_document(path: Path, root: Path) -> LoadedDocument:
    suffix = path.suffix.lower()
    loaded = _LOADERS.get(suffix)
    if loaded is None:
        raise KnowledgeReadError(f"不支持的知识文档格式：{path.suffix}（{path}）")

    reader, fmt = loaded
    try:
        text = reader(path)
    except OSError as exc:
        raise KnowledgeReadError(f"读取知识文档失败：{path}") from exc
    except UnicodeDecodeError as exc:
        raise KnowledgeReadError(f"知识文档不是 UTF-8 编码：{path}") from exc

    return LoadedDocument(
        source=path.relative_to(root).as_posix(),
        text=text,
        format=fmt,
    )


def _should_load(path: Path) -> bool:
    if not path.is_file():
        return False
    if path.name.startswith(".") or path.name.startswith("_"):
        return False
    if path.name.lower() in _META_FILENAMES:
        return False
    return path.suffix.lower() in _LOADERS


def load_documents(root: Path) -> list[LoadedDocument]:
    """按相对路径排序加载，保证每次入库顺序一致。"""
    if not root.is_dir():
        raise KnowledgeSourceMissingError(f"知识库目录不存在：{root}")

    documents = [
        load_document(path, root)
        for path in sorted(root.rglob("*"), key=lambda item: item.as_posix())
        if _should_load(path)
    ]
    return documents
