"""把知识文档切成可独立检索的小块。

这一层是纯函数：输入字符串，输出 Chunk 列表，不读文件、不碰 Chroma。
块长默认 400 字——bge-small-zh 的输入上限是 512 token，中文大约一字一 token，
留出标题和标点的余量后 400 字比较稳妥。
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from app.rag.loaders import LoadedDocument

DEFAULT_MAX_CHARS = 400

_HEADING_RE = re.compile(r"^(#{1,2})\s+(.+?)\s*$")
_SENTENCE_RE = re.compile(r"(?<=[。！？；!?;])")


@dataclass(frozen=True)
class Chunk:
    id: str
    source: str
    title: str
    section: str
    section_index: int
    chunk_index: int
    text: str

    @property
    def embedding_text(self) -> str:
        """用于算向量的文本：带上标题和小节名，避免块脱离上下文。"""
        if self.section and self.section != self.title:
            return f"{self.title}\n{self.section}\n{self.text}".strip()
        return f"{self.title}\n{self.text}".strip()


def normalize_text(raw: str) -> str:
    text = raw.replace("﻿", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def chunk_document(
    document: LoadedDocument,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
) -> list[Chunk]:
    if document.format == "markdown":
        return parse_markdown(
            document.source,
            document.text,
            max_chars=max_chars,
            title=document.title,
        )
    return parse_plain_text(
        document.source,
        document.text,
        max_chars=max_chars,
        title=document.title,
    )


def parse_plain_text(
    source: str,
    raw: str,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    title: str | None = None,
) -> list[Chunk]:
    text = normalize_text(raw)
    if not text:
        return []

    doc_title = title or Path(source).stem
    return _build_chunks(
        source=source,
        title=doc_title,
        section=doc_title,
        section_index=0,
        body=text,
        max_chars=max_chars,
    )


def parse_markdown(
    source: str,
    raw: str,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    title: str | None = None,
) -> list[Chunk]:
    text = normalize_text(raw)
    if not text:
        return []

    fallback_title = title or Path(source).stem
    doc_title = title
    first_h1_seen = False
    current_title: str | None = None
    current_lines: list[str] = []
    sections: list[tuple[str, str, int]] = []
    section_index = 0
    in_fence = False
    fence_marker = ""

    def flush() -> None:
        nonlocal section_index, current_lines
        body = "\n".join(current_lines).strip()
        # 只有真正有正文的小节才占序号；H1 标题和它之间的空行不会
        # 凭空制造一个 section_index。
        if body:
            section_title = current_title if current_title is not None else (doc_title or fallback_title)
            sections.append((section_title, body, section_index))
            section_index += 1
        current_lines = []

    for line in text.split("\n"):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            marker = stripped[:3]
            if not in_fence:
                in_fence = True
                fence_marker = marker
            elif stripped.startswith(fence_marker):
                in_fence = False
                fence_marker = ""
            current_lines.append(line)
            continue

        match = None if in_fence else _HEADING_RE.match(line)
        if match is None:
            current_lines.append(line)
            continue

        flush()
        heading = match.group(2).strip()
        if len(match.group(1)) == 1 and not first_h1_seen:
            first_h1_seen = True
            if doc_title is None:
                doc_title = heading
            current_title = doc_title
        else:
            current_title = heading

    flush()

    if doc_title is None:
        doc_title = fallback_title

    chunks: list[Chunk] = []
    for section_title, body, index in sections:
        if not body:
            continue
        chunks.extend(
            _build_chunks(
                source=source,
                title=doc_title,
                section=section_title,
                section_index=index,
                body=body,
                max_chars=max_chars,
            )
        )
    return chunks


def chunk_paragraphs(text: str, *, max_chars: int = DEFAULT_MAX_CHARS) -> list[str]:
    """按空行分段，再把小段合并到 max_chars 以内。"""
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    current: list[str] = []

    def current_length() -> int:
        return len("\n\n".join(current)) if current else 0

    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if current:
                chunks.append("\n\n".join(current))
                current = []
            chunks.extend(split_long_paragraph(paragraph, max_chars=max_chars))
            continue

        candidate_length = current_length() + (2 if current else 0) + len(paragraph)
        if current and candidate_length > max_chars:
            chunks.append("\n\n".join(current))
            current = []
        current.append(paragraph)

    if current:
        chunks.append("\n\n".join(current))
    return chunks


def split_long_paragraph(text: str, *, max_chars: int = DEFAULT_MAX_CHARS) -> list[str]:
    """先按中文句末标点切句；单句仍超长时硬切，保证不丢内容。"""
    if len(text) <= max_chars:
        return [text]

    sentences = [part for part in _SENTENCE_RE.split(text) if part]
    pieces: list[str] = []
    current = ""

    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                pieces.append(current)
                current = ""
            pieces.extend(sentence[start : start + max_chars] for start in range(0, len(sentence), max_chars))
            continue

        if current and len(current) + len(sentence) > max_chars:
            pieces.append(current)
            current = sentence
        else:
            current += sentence

    if current:
        pieces.append(current)
    return pieces


def _build_chunks(
    *,
    source: str,
    title: str,
    section: str,
    section_index: int,
    body: str,
    max_chars: int,
) -> list[Chunk]:
    return [
        Chunk(
            id=make_chunk_id(source, section_index, chunk_index),
            source=source,
            title=title,
            section=section,
            section_index=section_index,
            chunk_index=chunk_index,
            text=piece,
        )
        for chunk_index, piece in enumerate(chunk_paragraphs(body, max_chars=max_chars))
    ]


def make_chunk_id(source: str, section_index: int, chunk_index: int) -> str:
    """稳定 ID：文件名可读部分 + 路径哈希 + 小节号 + 小节内块号。"""
    base = re.sub(r"[^\w]+", "-", source.lower(), flags=re.UNICODE).strip("-") or "doc"
    digest = hashlib.sha1(source.encode("utf-8")).hexdigest()[:8]
    return f"{base}-{digest}-s{section_index}-c{chunk_index}"


def to_metadata(chunk: Chunk) -> dict[str, str | int]:
    return {
        "source": chunk.source,
        "title": chunk.title,
        "section": chunk.section,
        "section_index": chunk.section_index,
        "chunk_index": chunk.chunk_index,
    }
