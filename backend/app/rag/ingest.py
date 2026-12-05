"""命令行入库：python -m app.rag.ingest。

每次全量重建索引。知识库很小，全量重建比增量更新更简单、更可重复。
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

from app.config import get_settings
from app.rag.chunking import DEFAULT_MAX_CHARS, Chunk, chunk_document
from app.rag.errors import KnowledgeEmptyError, KnowledgeError
from app.rag.loaders import LoadedDocument, load_documents
from app.rag.store import KnowledgeStore, build_store

DEFAULT_KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


@dataclass(frozen=True)
class IngestResult:
    documents: int
    chunks: int
    collection: str


def collect_chunks(
    root: Path,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> tuple[list[LoadedDocument], list[tuple[LoadedDocument, list[Chunk]]]]:
    documents = load_documents(root)
    counts: list[tuple[LoadedDocument, list[Chunk]]] = []
    total = 0
    for document in documents:
        chunks = chunk_document(document, max_chars=max_chars)
        counts.append((document, chunks))
        total += len(chunks)

    if total == 0:
        raise KnowledgeEmptyError(f"知识库目录里没有可入库的正文：{root}")
    return documents, counts


def ingest_directory(
    root: Path,
    store: KnowledgeStore,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> IngestResult:
    _, counts = collect_chunks(root, max_chars=max_chars)
    chunks = [chunk for _, doc_chunks in counts for chunk in doc_chunks]
    written = store.rebuild(chunks)
    return IngestResult(
        documents=len(counts),
        chunks=written,
        collection=store.collection_name,
    )


def _print_summary(
    counts: list[tuple[LoadedDocument, list[Chunk]]],
    *,
    dry_run: bool,
) -> None:
    for document, chunks in counts:
        print(f"- {document.source}: {len(chunks)} 个切块")
    total = sum(len(chunks) for _, chunks in counts)
    suffix = "（dry-run，不写入向量库）" if dry_run else ""
    print(f"合计：{len(counts)} 个文档，{total} 个切块{suffix}")


def _configure_stdio() -> None:
    # Windows 默认可能用 GBK 输出，Git Bash / 日志里中文会变成乱码。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="把 backend/knowledge 下的文档切块并写入 Chroma")
    parser.add_argument(
        "--knowledge-dir",
        type=Path,
        default=DEFAULT_KNOWLEDGE_DIR,
        help=f"知识库目录（默认：{DEFAULT_KNOWLEDGE_DIR}）",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=DEFAULT_MAX_CHARS,
        help=f"单个切块的最大字数（默认：{DEFAULT_MAX_CHARS}）",
    )
    parser.add_argument("--dry-run", action="store_true", help="只扫描和切块，不加载模型、不写向量库")
    args = parser.parse_args(argv)

    try:
        root = args.knowledge_dir.resolve()
        print(f"扫描知识库：{root}")
        documents, counts = collect_chunks(root, max_chars=args.max_chars)
        _print_summary(counts, dry_run=args.dry_run)
        if args.dry_run:
            return 0

        settings = get_settings()
        print(f"正在加载嵌入模型：{settings.embedding_model}（首次运行会下载约 90MB）")
        store = build_store(settings)
        try:
            written = store.rebuild([chunk for _, chunks in counts for chunk in chunks])
        finally:
            store.close()
    except KnowledgeError as exc:
        print(f"入库失败：{exc}", file=sys.stderr)
        return 1

    print(f"入库完成：{len(documents)} 个文档，{written} 个切块 -> {store.collection_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
