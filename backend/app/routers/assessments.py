from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.chat.service import to_citation_list
from app.db import get_db
from app.interpret import AssessmentNotFoundError, InterpretError, InterpretService
from app.llm.client import get_llm_client
from app.llm.errors import LLMError
from app.models import Assessment
from app.rag.service import get_knowledge_service
from app.reports import build_report
from app.safety import DISCLAIMER
from app.scales import AnswerValidationError, Band, Scale, get_scale, score_answers
from app.schemas import (
    AssessmentCreate,
    AssessmentListOut,
    AssessmentReportOut,
    AssessmentSummaryOut,
    BandOut,
    InterpretResponse,
)

router = APIRouter(prefix="/api/assessments", tags=["assessments"])


def _to_response(record: Assessment, scale: Scale, band: Band) -> AssessmentReportOut:
    report = build_report(
        scale,
        total_score=record.total_score,
        max_score=record.max_score,
        band_label=record.band_label,
        crisis_flag=record.crisis_flag,
    )
    return AssessmentReportOut(
        id=record.id,
        scale_id=record.scale_id,
        scale_version=record.scale_version,
        total_score=record.total_score,
        max_score=record.max_score,
        band=BandOut(min_score=band.min_score, max_score=band.max_score, label=band.label),
        crisis_flag=record.crisis_flag,
        created_at=record.created_at,
        report=report,
    )


@router.post("", response_model=AssessmentReportOut, status_code=201)
def create_assessment(
    payload: AssessmentCreate,
    db: Session = Depends(get_db),
) -> AssessmentReportOut:
    scale = get_scale(payload.scale_id)
    if scale is None:
        raise HTTPException(status_code=404, detail=f"未知量表: {payload.scale_id}")

    try:
        result = score_answers(scale, payload.answers)
    except AnswerValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    record = Assessment(
        scale_id=scale.id,
        scale_version=scale.version,
        answers=payload.answers,
        total_score=result.total_score,
        max_score=result.max_score,
        band_label=result.band.label,
        crisis_flag=result.crisis_flag,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return _to_response(record, scale, result.band)


def _to_summary(record: Assessment) -> AssessmentSummaryOut:
    scale = get_scale(record.scale_id)
    return AssessmentSummaryOut(
        id=record.id,
        scale_id=record.scale_id,
        scale_name=scale.name if scale else record.scale_id,
        total_score=record.total_score,
        max_score=record.max_score,
        band_label=record.band_label,
        crisis_flag=record.crisis_flag,
        created_at=record.created_at,
    )


@router.get("", response_model=AssessmentListOut)
def list_assessments(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> AssessmentListOut:
    total = db.scalar(select(func.count()).select_from(Assessment)) or 0
    records = db.scalars(
        select(Assessment)
        .order_by(Assessment.created_at.desc(), Assessment.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    return AssessmentListOut(
        items=[_to_summary(record) for record in records],
        total=total,
    )


@router.get("/{assessment_id}", response_model=AssessmentReportOut)
def get_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
) -> AssessmentReportOut:
    record = db.get(Assessment, assessment_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"测评不存在: {assessment_id}")

    scale = get_scale(record.scale_id)
    if scale is None:
        raise HTTPException(status_code=500, detail=f"测评引用的量表已不存在: {record.scale_id}")

    band = next((band for band in scale.bands if band.label == record.band_label), None)
    if band is None:
        raise HTTPException(
            status_code=500,
            detail=f"量表 {scale.id} 中找不到分级: {record.band_label}",
        )

    return _to_response(record, scale, band)


def get_interpret_service(
    db: Session = Depends(get_db),
    knowledge=Depends(get_knowledge_service),
    llm=Depends(get_llm_client),
) -> InterpretService:
    return InterpretService(db, knowledge, llm)


@router.post("/{assessment_id}/interpret", response_model=InterpretResponse)
def interpret_assessment(
    assessment_id: int,
    service: InterpretService = Depends(get_interpret_service),
) -> InterpretResponse:
    try:
        result = service.interpret(assessment_id)
    except AssessmentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except InterpretError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return InterpretResponse(
        interpretation=result.interpretation,
        citations=to_citation_list(result.citations),
        crisis=result.crisis,
        llm_used=result.llm_used,
        disclaimer=DISCLAIMER,
    )
