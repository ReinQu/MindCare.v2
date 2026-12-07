from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query

from app.knowledge import (
    ArticleSummary,
    default_knowledge_dir,
    get_wiki_article,
    list_wiki_articles,
)
from app.rag.errors import KnowledgeError
from app.rag.service import KnowledgeService, get_knowledge_service
from app.schemas import (
    KnowledgeHitOut,
    KnowledgeSearchOut,
    WikiArticleDetailOut,
    WikiArticleListOut,
    WikiArticleSectionOut,
    WikiArticleSummaryOut,
    WikiScaleLinkOut,
)

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


def get_knowledge_dir() -> Path:
    return default_knowledge_dir()


def _to_summary_out(article: ArticleSummary) -> WikiArticleSummaryOut:
    return WikiArticleSummaryOut(
        slug=article.slug,
        source=article.source,
        title=article.title,
        summary=article.summary,
        tags=list(article.tags),
        section_count=article.section_count,
        updated_at=article.updated_at,
    )


@router.get("/search", response_model=KnowledgeSearchOut)
def search_knowledge(
    q: str = Query(..., min_length=1, max_length=500, description="要检索的问题"),
    k: int = Query(4, ge=1, le=10, description="返回的片段数量"),
    service: KnowledgeService = Depends(get_knowledge_service),
) -> KnowledgeSearchOut:
    query = q.strip()
    if not query:
        raise HTTPException(status_code=422, detail="查询内容不能为空")

    try:
        hits = service.retrieve(query, top_k=k)
    except KnowledgeError as exc:
        # 未入库、模型不一致、模型加载失败都属于「服务暂时不可用」，
        # 统一返回 503，前端可以提示用户先运行入库脚本。
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    items = [
        KnowledgeHitOut(
            chunk_id=hit.chunk_id,
            text=hit.text,
            score=hit.score,
            source=hit.source,
            title=hit.title,
            section=hit.section,
            chunk_index=hit.chunk_index,
            section_index=hit.section_index,
        )
        for hit in hits
    ]
    return KnowledgeSearchOut(query=query, items=items, total=len(items))


@router.get("/articles", response_model=WikiArticleListOut)
def read_wiki_articles(
    tag: str | None = Query(None, max_length=32),
    knowledge_dir: Path = Depends(get_knowledge_dir),
) -> WikiArticleListOut:
    articles = list_wiki_articles(knowledge_dir)
    if tag and tag.strip():
        wanted = tag.strip()
        articles = [item for item in articles if wanted in item.tags]
    return WikiArticleListOut(
        items=[_to_summary_out(item) for item in articles],
        total=len(articles),
    )


@router.get("/articles/{slug}", response_model=WikiArticleDetailOut)
def read_wiki_article(
    slug: str,
    knowledge_dir: Path = Depends(get_knowledge_dir),
) -> WikiArticleDetailOut:
    article = get_wiki_article(slug, knowledge_dir)
    if article is None:
        raise HTTPException(status_code=404, detail=f"知识库文章不存在: {slug}")
    return WikiArticleDetailOut(
        slug=article.slug,
        source=article.source,
        title=article.title,
        summary=article.summary,
        tags=list(article.tags),
        updated_at=article.updated_at,
        sections=[
            WikiArticleSectionOut(
                index=sec.index,
                anchor=sec.anchor,
                title=sec.title,
                markdown=sec.markdown,
            )
            for sec in article.sections
        ],
        related=[_to_summary_out(item) for item in article.related],
        scale_links=[
            WikiScaleLinkOut(label=link.label, to=link.to) for link in article.scale_links
        ],
    )
