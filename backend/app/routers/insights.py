"""M10：测评趋势路由。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.insights import build_trend
from app.schemas import (
    TrendPointOut,
    TrendReferenceLineOut,
    TrendResponseOut,
    TrendSummaryOut,
)

router = APIRouter(prefix="/api/insights", tags=["insights"])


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
    )
