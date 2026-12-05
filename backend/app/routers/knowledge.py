from fastapi import APIRouter, Depends, HTTPException, Query

from app.rag.errors import KnowledgeError
from app.rag.service import KnowledgeService, get_knowledge_service
from app.schemas import KnowledgeHitOut, KnowledgeSearchOut

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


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
        )
        for hit in hits
    ]
    return KnowledgeSearchOut(query=query, items=items, total=len(items))
