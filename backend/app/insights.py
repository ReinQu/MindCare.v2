"""M10：量表测评趋势聚合（不补零、如实保留时间序列与分级参考线）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assessment
from app.scales import Scale, get_scale

TrendDirection = Literal["improved", "stable", "worsened", "insufficient"]


@dataclass(frozen=True)
class TrendPoint:
    id: int
    created_at: datetime
    total_score: int
    max_score: int
    band_label: str
    crisis_flag: bool


@dataclass(frozen=True)
class TrendReferenceLine:
    score: int
    label: str


@dataclass(frozen=True)
class TrendSummary:
    count: int
    latest_score: int | None
    previous_score: int | None
    delta: int | None
    direction: TrendDirection


@dataclass(frozen=True)
class TrendData:
    scale_id: str
    scale_name: str
    max_score: int
    points: tuple[TrendPoint, ...]
    reference_lines: tuple[TrendReferenceLine, ...]
    summary: TrendSummary


def _extract_reference_lines(scale: Scale) -> tuple[TrendReferenceLine, ...]:
    lines: list[TrendReferenceLine] = []
    for band in scale.bands:
        if band.min_score > 0:
            lines.append(TrendReferenceLine(score=band.min_score, label=band.label))
    return tuple(lines)


def build_trend(db: Session, scale_id: str, *, limit: int = 30) -> TrendData | None:
    scale = get_scale(scale_id)
    if scale is None:
        return None

    # 先按时间倒序取最近 limit 条，再翻转为升序用于折线图从左到右绘制。
    rows = list(
        db.scalars(
            select(Assessment)
            .where(Assessment.scale_id == scale.id)
            .order_by(Assessment.created_at.desc(), Assessment.id.desc())
            .limit(limit)
        ).all()
    )
    rows.reverse()

    points = tuple(
        TrendPoint(
            id=row.id,
            created_at=row.created_at,
            total_score=row.total_score,
            max_score=row.max_score,
            band_label=row.band_label,
            crisis_flag=row.crisis_flag,
        )
        for row in rows
    )

    count = len(points)
    if count == 0:
        summary = TrendSummary(
            count=0,
            latest_score=None,
            previous_score=None,
            delta=None,
            direction="insufficient",
        )
    elif count == 1:
        summary = TrendSummary(
            count=1,
            latest_score=points[0].total_score,
            previous_score=None,
            delta=None,
            direction="insufficient",
        )
    else:
        latest = points[-1].total_score
        prev = points[-2].total_score
        delta = latest - prev
        if delta < 0:
            direction: TrendDirection = "improved"
        elif delta > 0:
            direction = "worsened"
        else:
            direction = "stable"
        summary = TrendSummary(
            count=count,
            latest_score=latest,
            previous_score=prev,
            delta=delta,
            direction=direction,
        )

    return TrendData(
        scale_id=scale.id,
        scale_name=scale.name,
        max_score=scale.max_score,
        points=points,
        reference_lines=_extract_reference_lines(scale),
        summary=summary,
    )
