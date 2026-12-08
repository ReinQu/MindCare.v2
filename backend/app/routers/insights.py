"""M10：测评趋势路由（含确定性规则分析 + 按需 AI 深度分析）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.chat.service import to_citation_list
from app.db import get_db
from app.insights import build_trend
from app.llm.client import LLMClient, get_llm_client
from app.llm.errors import LLMError
from app.llm.prompts import (
    build_trend_analysis_messages,
    clean_answer,
    strip_citation_markers,
)
from app.rag.service import KnowledgeService, get_knowledge_service
from app.rag.store import SearchHit
from app.reports import DISCLAIMER
from app.schemas import (
    TrendAiAnalysisOut,
    TrendAiAnalysisRequest,
    TrendAnalysisOut,
    TrendPointOut,
    TrendReferenceLineOut,
    TrendResponseOut,
    TrendSummaryOut,
)

router = APIRouter(prefix="/api/insights", tags=["insights"])

_DIRECTION_LABELS = {
    "improved": "较上次改善",
    "stable": "与上次持平",
    "worsened": "较上次上升",
    "insufficient": "样本不足",
}

_SCALE_RETRIEVE_QUERY = {
    "phq9": "抑郁 情绪低落 自我照顾 睡眠 行动激活 专业求助",
    "gad7": "焦虑 担心 放松 呼吸 压力管理 专业求助",
}


@router.get("/trend", response_model=TrendResponseOut)
def read_trend(
    scale_id: str = Query("phq9", min_length=1, max_length=32),
    limit: int = Query(30, ge=2, le=100),
    db: Session = Depends(get_db),
) -> TrendResponseOut:
    data = build_trend(db, scale_id.strip().lower(), limit=limit)
    if data is None:
        raise HTTPException(status_code=404, detail=f"未知量表: {scale_id}")

    return TrendResponseOut(
        scale_id=data.scale_id,
        scale_name=data.scale_name,
        max_score=data.max_score,
        points=[
            TrendPointOut(
                id=p.id,
                created_at=p.created_at,
                total_score=p.total_score,
                max_score=p.max_score,
                band_label=p.band_label,
                crisis_flag=p.crisis_flag,
            )
            for p in data.points
        ],
        reference_lines=[
            TrendReferenceLineOut(score=line.score, label=line.label)
            for line in data.reference_lines
        ],
        summary=TrendSummaryOut(
            count=data.summary.count,
            latest_score=data.summary.latest_score,
            previous_score=data.summary.previous_score,
            delta=data.summary.delta,
            direction=data.summary.direction,
        ),
        analysis=(
            TrendAnalysisOut(
                level=data.analysis.level,
                headline=data.analysis.headline,
                overview=data.analysis.overview,
                suggestions=list(data.analysis.suggestions),
                crisis_reminder=data.analysis.crisis_reminder,
            )
            if data.analysis is not None
            else None
        ),
    )


@router.post("/trend/ai-analysis", response_model=TrendAiAnalysisOut)
def analyze_trend_with_ai(
    payload: TrendAiAnalysisRequest,
    db: Session = Depends(get_db),
    knowledge: KnowledgeService = Depends(get_knowledge_service),
    llm: LLMClient = Depends(get_llm_client),
) -> TrendAiAnalysisOut:
    data = build_trend(db, payload.scale_id.strip().lower(), limit=payload.limit)
    if data is None:
        raise HTTPException(status_code=404, detail=f"未知量表: {payload.scale_id}")

    if len(data.points) < 2:
        raise HTTPException(status_code=400, detail="至少需要 2 次测评记录才能生成 AI 趋势分析")

    # 危机红线优先：最近一次测评触发危机提示时，直接返回安全求助指引，不调用 LLM。
    if data.points[-1].crisis_flag:
        return TrendAiAnalysisOut(
            scale_id=data.scale_id,
            scale_name=data.scale_name,
            analysis=(
                "最近一次测评触发了危机提示，安全支持优先于 AI 趋势分析。"
                "请优先拨打全国心理援助热线 12356、急救 120 或报警 110，"
                "并尽快联系身边可信任的亲友陪伴或预约专业心理门诊。"
            ),
            citations=[],
            crisis=True,
            llm_used=False,
            disclaimer=DISCLAIMER,
        )

    query = _SCALE_RETRIEVE_QUERY.get(data.scale_id, f"{data.scale_name} 情绪自助 专业支持")
    relevant: list[SearchHit] = []
    try:
        hits = knowledge.retrieve(query, top_k=3)
        relevant = [hit for hit in hits if hit.score >= 0.45]
    except Exception:
        # 知识库未入库或检索异常时不阻塞趋势分析，降级为无资料通用分析。
        relevant = []

    points_lines = [
        (
            f"- {p.created_at.strftime('%Y-%m-%d %H:%M')}：{p.total_score}/{p.max_score} 分"
            f"（{p.band_label}）{' [含危机提示]' if p.crisis_flag else ''}"
        )
        for p in data.points
    ]
    delta = data.summary.delta or 0
    delta_text = f"+{delta} 分" if delta > 0 else f"{delta} 分"
    messages = build_trend_analysis_messages(
        scale_name=data.scale_name,
        max_score=data.max_score,
        points_summary="\n".join(points_lines),
        direction_label=_DIRECTION_LABELS[data.summary.direction],
        delta_text=delta_text,
        hits=relevant,
    )

    try:
        raw = llm.complete(messages, temperature=0.3)
    except LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    cleaned = clean_answer(strip_citation_markers(raw))
    return TrendAiAnalysisOut(
        scale_id=data.scale_id,
        scale_name=data.scale_name,
        analysis=cleaned,
        citations=to_citation_list(relevant),
        crisis=False,
        llm_used=True,
        disclaimer=DISCLAIMER,
    )
