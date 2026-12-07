"""自我探索路由：维度自查量表与结果读写（任务 2 再接入引导反思）。"""

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.chat.service import to_citation_list
from app.db import get_db
from app.explore import (
    EXPLORE_DISCLAIMER,
    EXPLORE_UNREVIEWED_NOTICE,
    ExploreReflectionService,
    ExploreValidationError,
    get_explore_reflection_service,
    get_explore_scale,
    get_reflection_prompt,
    list_explore_scales,
    list_reflection_prompts,
    score_explore_scale,
)
from app.models import ExploreAssessment, ExploreReflection
from app.safety import CRISIS_CHAT_RESOURCES
from app.schemas import (
    CitationOut,
    CrisisResourceOut,
    ExploreAssessmentCreate,
    ExploreAssessmentListOut,
    ExploreAssessmentOut,
    ExploreDimensionDefOut,
    ExploreDimensionResultOut,
    ExplorePromptOut,
    ExploreQuestionOut,
    ExploreReflectionCreate,
    ExploreReflectionListOut,
    ExploreReflectionOut,
    ExploreReflectionStructuredOut,
    ExploreScaleDetailOut,
    ExploreScaleSummaryOut,
)

router = APIRouter(prefix="/api/explore", tags=["explore"])


def _to_assessment_out(record: ExploreAssessment) -> ExploreAssessmentOut:
    scale = get_explore_scale(record.kind)
    return ExploreAssessmentOut(
        id=record.id,
        kind=record.kind,
        scale_name=scale.name if scale else record.kind,
        version=record.version,
        dimensions=[ExploreDimensionResultOut(**item) for item in record.dimensions],
        summary_label=record.summary_label,
        summary_note=record.summary_note,
        disclaimer=EXPLORE_DISCLAIMER,
        unreviewed_notice=EXPLORE_UNREVIEWED_NOTICE,
        created_at=record.created_at,
    )


@router.get("/scales", response_model=list[ExploreScaleSummaryOut])
def read_explore_scales() -> list[ExploreScaleSummaryOut]:
    return [
        ExploreScaleSummaryOut(
            kind=scale.kind,
            name=scale.name,
            subtitle=scale.subtitle,
            version=scale.version,
            question_count=len(scale.questions),
            dimension_count=len(scale.dimensions),
        )
        for scale in list_explore_scales()
    ]


@router.get("/scales/{kind}", response_model=ExploreScaleDetailOut)
def read_explore_scale(kind: str) -> ExploreScaleDetailOut:
    scale = get_explore_scale(kind)
    if scale is None:
        raise HTTPException(status_code=404, detail=f"未知探索量表: {kind}")
    return ExploreScaleDetailOut(
        kind=scale.kind,
        name=scale.name,
        subtitle=scale.subtitle,
        version=scale.version,
        description=scale.description,
        options=list(scale.options),
        dimensions=[
            ExploreDimensionDefOut(
                id=dim.id,
                name=dim.name,
                short_label=dim.short_label,
                protective_role=dim.protective_role,
                potential_cost=dim.potential_cost,
            )
            for dim in scale.dimensions
        ],
        questions=[
            ExploreQuestionOut(
                id=q.id,
                dimension_id=q.dimension_id,
                text=q.text,
            )
            for q in scale.questions
        ],
        disclaimer=EXPLORE_DISCLAIMER,
        unreviewed_notice=EXPLORE_UNREVIEWED_NOTICE,
    )


@router.post("/assessments", response_model=ExploreAssessmentOut, status_code=201)
def create_explore_assessment(
    payload: ExploreAssessmentCreate,
    db: Session = Depends(get_db),
) -> ExploreAssessmentOut:
    scale = get_explore_scale(payload.kind)
    if scale is None:
        raise HTTPException(status_code=404, detail=f"未知探索量表: {payload.kind}")

    try:
        result = score_explore_scale(scale, payload.answers)
    except ExploreValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    record = ExploreAssessment(
        kind=result.kind,
        version=result.version,
        answers=payload.answers,
        dimensions=[asdict(dim) for dim in result.dimensions],
        summary_label=result.summary_label,
        summary_note=result.summary_note,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_assessment_out(record)


@router.get("/assessments", response_model=ExploreAssessmentListOut)
def list_explore_assessments(
    kind: str | None = Query(None, max_length=32),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ExploreAssessmentListOut:
    count_stmt = select(func.count()).select_from(ExploreAssessment)
    list_stmt = select(ExploreAssessment)
    if kind:
        cleaned_kind = kind.strip().lower()
        count_stmt = count_stmt.where(ExploreAssessment.kind == cleaned_kind)
        list_stmt = list_stmt.where(ExploreAssessment.kind == cleaned_kind)

    total = db.scalar(count_stmt) or 0
    records = db.scalars(
        list_stmt.order_by(ExploreAssessment.created_at.desc(), ExploreAssessment.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    return ExploreAssessmentListOut(
        items=[_to_assessment_out(record) for record in records],
        total=total,
    )


@router.get("/assessments/{assessment_id}", response_model=ExploreAssessmentOut)
def get_explore_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
) -> ExploreAssessmentOut:
    record = db.get(ExploreAssessment, assessment_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"探索记录不存在: {assessment_id}")
    return _to_assessment_out(record)


def _format_assessment_context(record: ExploreAssessment) -> str:
    dim_lines = [
        f"- {item.get('short_label', item.get('id'))}：均分 {item.get('average')} / 5（{item.get('level')}）"
        for item in record.dimensions
    ]
    return f"自查摘要：{record.summary_label}\n" + "\n".join(dim_lines)


def _to_reflection_out(record: ExploreReflection) -> ExploreReflectionOut:
    card = get_reflection_prompt(record.prompt_id)
    raw_structured = record.structured_output or {}
    return ExploreReflectionOut(
        id=record.id,
        prompt_id=record.prompt_id,
        prompt_title=card.title if card else record.prompt_id,
        text=record.text,
        assessment_id=record.assessment_id,
        structured_output=ExploreReflectionStructuredOut(**raw_structured),
        citations=[CitationOut(**item) for item in (record.citations or [])],
        crisis=record.crisis,
        resources=[CrisisResourceOut(**item) for item in (record.resources or [])],
        llm_used=record.llm_used,
        disclaimer=EXPLORE_DISCLAIMER,
        unreviewed_notice=EXPLORE_UNREVIEWED_NOTICE,
        created_at=record.created_at,
    )


@router.get("/prompts", response_model=list[ExplorePromptOut])
def read_reflection_prompts() -> list[ExplorePromptOut]:
    return [
        ExplorePromptOut(
            id=card.id,
            title=card.title,
            subtitle=card.subtitle,
            placeholder=card.placeholder,
        )
        for card in list_reflection_prompts()
    ]


@router.post("/reflections", response_model=ExploreReflectionOut, status_code=201)
def create_explore_reflection(
    payload: ExploreReflectionCreate,
    db: Session = Depends(get_db),
    service: ExploreReflectionService = Depends(get_explore_reflection_service),
) -> ExploreReflectionOut:
    card = get_reflection_prompt(payload.prompt_id)
    if card is None:
        raise HTTPException(status_code=422, detail=f"未知引导卡: {payload.prompt_id}")

    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="自由书写内容不能为空")

    assessment_context: str | None = None
    linked_assessment_id: int | None = None
    if payload.assessment_id is not None:
        assessment = db.get(ExploreAssessment, payload.assessment_id)
        if assessment is None:
            raise HTTPException(
                status_code=404,
                detail=f"关联的探索自查记录不存在: {payload.assessment_id}",
            )
        linked_assessment_id = assessment.id
        assessment_context = _format_assessment_context(assessment)

    result = service.reflect(card, text, assessment_context=assessment_context)
    citations = to_citation_list(result.citations)
    resources = (
        [CrisisResourceOut(name=name, phone=phone) for name, phone in CRISIS_CHAT_RESOURCES]
        if result.crisis
        else []
    )

    record = ExploreReflection(
        prompt_id=card.id,
        text=text,
        assessment_id=linked_assessment_id,
        structured_output=result.structured_output.model_dump(),
        citations=[c.model_dump() for c in citations],
        crisis=result.crisis,
        resources=[r.model_dump() for r in resources],
        llm_used=result.llm_used,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_reflection_out(record)


@router.get("/reflections", response_model=ExploreReflectionListOut)
def list_explore_reflections(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ExploreReflectionListOut:
    total = db.scalar(select(func.count()).select_from(ExploreReflection)) or 0
    records = db.scalars(
        select(ExploreReflection)
        .order_by(ExploreReflection.created_at.desc(), ExploreReflection.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return ExploreReflectionListOut(
        items=[_to_reflection_out(record) for record in records],
        total=total,
    )


@router.delete("/reflections/{reflection_id}", status_code=204)
def delete_explore_reflection(
    reflection_id: int,
    db: Session = Depends(get_db),
) -> Response:
    record = db.get(ExploreReflection, reflection_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"反思记录不存在: {reflection_id}")
    db.delete(record)
    db.commit()
    return Response(status_code=204)
