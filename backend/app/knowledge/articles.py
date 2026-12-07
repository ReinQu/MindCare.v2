"""知识库 Wiki 文章读取与小节锚点解析。

小节编号规则严格与 app/rag/chunking.py 的 parse_markdown 对齐：
只有真正包含正文的小节才占用 section_index（s0, s1, s2...），
确保 RAG 引用中的 section_index 与前端阅读页锚点 #s{n} 一一对应、绝不错位。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.rag.chunking import normalize_text

_HEADING_RE = re.compile(r"^(#{1,2})\s+(.+?)\s*$")


@dataclass(frozen=True)
class ScaleLink:
    label: str
    to: str


@dataclass(frozen=True)
class ArticleSection:
    index: int
    anchor: str
    title: str
    markdown: str


@dataclass(frozen=True)
class ArticleSummary:
    slug: str
    source: str
    title: str
    summary: str
    tags: tuple[str, ...]
    section_count: int
    updated_at: str


@dataclass(frozen=True)
class ArticleDetail:
    slug: str
    source: str
    title: str
    summary: str
    tags: tuple[str, ...]
    updated_at: str
    sections: tuple[ArticleSection, ...]
    related: tuple[ArticleSummary, ...]
    scale_links: tuple[ScaleLink, ...]


def default_knowledge_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "knowledge"


def parse_article_sections(source: str, raw: str) -> tuple[str, list[ArticleSection]]:
    """按与 chunking.parse_markdown 完全相同的规则拆分小节，生成稳定锚点 s0/s1/...。"""
    text = normalize_text(raw)
    fallback_title = Path(source).stem
    if not text:
        return fallback_title, []

    doc_title: str | None = None
    first_h1_seen = False
    current_title: str | None = None
    current_lines: list[str] = []
    sections: list[ArticleSection] = []
    section_index = 0
    in_fence = False
    fence_marker = ""

    def flush() -> None:
        nonlocal section_index, current_lines
        body = "\n".join(current_lines).strip()
        if body:
            section_title = (
                current_title if current_title is not None else (doc_title or fallback_title)
            )
            sections.append(
                ArticleSection(
                    index=section_index,
                    anchor=f"s{section_index}",
                    title=section_title,
                    markdown=body,
                )
            )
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
            doc_title = heading
            current_title = doc_title
        else:
            current_title = heading

    flush()
    return doc_title or fallback_title, sections


def _read_manifest(knowledge_dir: Path) -> list[dict]:
    manifest_path = knowledge_dir / "wiki.json"
    if not manifest_path.is_file():
        return []
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    articles = raw.get("articles", []) if isinstance(raw, dict) else []
    return [item for item in articles if isinstance(item, dict)]


def _file_updated_iso(path: Path) -> str:
    mtime = path.stat().st_mtime
    return datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()


def _load_all_entries(
    knowledge_dir: Path,
) -> tuple[list[ArticleSummary], dict[str, tuple[dict, ArticleSummary, list[ArticleSection]]]]:
    manifest = _read_manifest(knowledge_dir)
    summaries: list[ArticleSummary] = []
    by_slug: dict[str, tuple[dict, ArticleSummary, list[ArticleSection]]] = {}

    for entry in manifest:
        slug = str(entry.get("slug", "")).strip()
        source = str(entry.get("source", "")).strip()
        if not slug or not source:
            continue
        # 严格限制在 knowledge_dir 内部，杜绝路径穿越。
        file_path = (knowledge_dir / source).resolve()
        if knowledge_dir.resolve() not in file_path.parents or not file_path.is_file():
            continue

        raw_md = file_path.read_text(encoding="utf-8")
        title, sections = parse_article_sections(source, raw_md)
        summary = ArticleSummary(
            slug=slug,
            source=source,
            title=title,
            summary=str(entry.get("summary", "")).strip(),
            tags=tuple(str(tag) for tag in entry.get("tags", []) if str(tag).strip()),
            section_count=len(sections),
            updated_at=_file_updated_iso(file_path),
        )
        summaries.append(summary)
        by_slug[slug] = (entry, summary, sections)

    return summaries, by_slug


def list_wiki_articles(knowledge_dir: Path | None = None) -> list[ArticleSummary]:
    root = knowledge_dir or default_knowledge_dir()
    summaries, _ = _load_all_entries(root)
    return summaries


def get_wiki_article(slug: str, knowledge_dir: Path | None = None) -> ArticleDetail | None:
    root = knowledge_dir or default_knowledge_dir()
    _, by_slug = _load_all_entries(root)
    cleaned = slug.strip()
    if cleaned.endswith(".md"):
        cleaned = cleaned[:-3]
    found = by_slug.get(cleaned)
    if found is None:
        return None

    entry, summary, sections = found
    related_slugs = [str(item) for item in entry.get("related", [])]
    related = tuple(by_slug[rel][1] for rel in related_slugs if rel in by_slug)
    scale_links = tuple(
        ScaleLink(label=str(link["label"]), to=str(link["to"]))
        for link in entry.get("scale_links", [])
        if isinstance(link, dict) and link.get("label") and link.get("to")
    )

    return ArticleDetail(
        slug=summary.slug,
        source=summary.source,
        title=summary.title,
        summary=summary.summary,
        tags=summary.tags,
        updated_at=summary.updated_at,
        sections=tuple(sections),
        related=related,
        scale_links=scale_links,
    )
