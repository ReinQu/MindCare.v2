from fastapi.testclient import TestClient

from app.chat.service import to_citation_list
from app.knowledge import (
    default_knowledge_dir,
    get_wiki_article,
    list_wiki_articles,
    parse_article_sections,
)
from app.main import app
from app.rag.chunking import parse_markdown
from app.rag.loaders import load_documents
from app.rag.service import get_knowledge_service

from tests.fakes import FakeKnowledgeService, make_hit


def test_wiki_manifest_covers_all_ten_articles_and_is_not_ingested() -> None:
    knowledge_dir = default_knowledge_dir()
    articles = list_wiki_articles(knowledge_dir)
    assert len(articles) == 10

    loaded = load_documents(knowledge_dir)
    sources = {doc.source for doc in loaded}
    assert "wiki.json" not in sources
    assert {article.source for article in articles} == sources


def test_article_section_indices_match_rag_chunking_exactly() -> None:
    """关键不变式：Wiki 解析出的 s0/s1/... 必须与 RAG 切块的 section_index 严格对齐。"""
    knowledge_dir = default_knowledge_dir()
    for summary in list_wiki_articles(knowledge_dir):
        raw = (knowledge_dir / summary.source).read_text(encoding="utf-8")
        _, wiki_sections = parse_article_sections(summary.source, raw)
        rag_chunks = parse_markdown(summary.source, raw)

        wiki_pairs = {(sec.index, sec.title) for sec in wiki_sections}
        rag_pairs = {(chunk.section_index, chunk.section) for chunk in rag_chunks}
        assert wiki_pairs == rag_pairs, f"{summary.slug} 小节号与 RAG 切块不一致"


def test_wiki_articles_api_list_filter_detail_and_404() -> None:
    client = TestClient(app)
    try:
        listing = client.get("/api/knowledge/articles")
        assert listing.status_code == 200
        body = listing.json()
        assert body["total"] == 10

        filtered = client.get("/api/knowledge/articles?tag=自我探索")
        assert filtered.status_code == 200
        assert filtered.json()["total"] == 2

        detail = client.get("/api/knowledge/articles/09-relationship-patterns")
        assert detail.status_code == 200
        d = detail.json()
        assert d["slug"] == "09-relationship-patterns"
        assert d["sections"][0]["anchor"] == "s0"
        assert len(d["related"]) >= 1
        assert len(d["scale_links"]) >= 1

        # 兼容带 .md 后缀的查询
        with_ext = client.get("/api/knowledge/articles/09-relationship-patterns.md")
        assert with_ext.status_code == 200
        assert with_ext.json()["slug"] == "09-relationship-patterns"

        assert client.get("/api/knowledge/articles/not-found").status_code == 404
        assert get_wiki_article("../main") is None
    finally:
        client.close()


def test_search_and_citation_propagate_section_index() -> None:
    hit = make_hit(source="04-stress-sleep-and-scores.md", section_index=2)
    citations = to_citation_list([hit])
    assert citations[0].section_index == 2

    app.dependency_overrides[get_knowledge_service] = lambda: FakeKnowledgeService([hit])
    client = TestClient(app)
    try:
        resp = client.get("/api/knowledge/search?q=失眠")
        assert resp.status_code == 200
        assert resp.json()["items"][0]["section_index"] == 2
    finally:
        client.close()
        app.dependency_overrides.clear()
