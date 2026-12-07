"""M10：隐私与数据主权路由（全量 JSON 导出 + 事务安全顺序清空）。

严格遵守：
1. 导出内容永不包含 API Key 或 settings.local.json；
2. 删除业务数据时保留 settings.local.json，且显式按子表 → 父表顺序删除（不依赖 SQLite 外键开关）。
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import (
    Assessment,
    ChatMessage,
    ChatSession,
    ExploreAssessment,
    ExploreReflection,
)
from app.schemas import DataClearOut

router = APIRouter(prefix="/api/data", tags=["data"])

EXPORT_SCHEMA_VERSION = "2.0"


@router.get("/export")
def export_all_data(db: Session = Depends(get_db)) -> dict[str, object]:
    assessments = db.scalars(select(Assessment).order_by(Assessment.id.asc())).all()
    sessions = db.scalars(select(ChatSession).order_by(ChatSession.created_at.asc())).all()
    explore_assessments = db.scalars(
        select(ExploreAssessment).order_by(ExploreAssessment.id.asc())
    ).all()
    explore_reflections = db.scalars(
        select(ExploreReflection).order_by(ExploreReflection.id.asc())
    ).all()

    return {
        "schema_version": EXPORT_SCHEMA_VERSION,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "note": "本备份包含 MindCare v2 全部本地业务数据，不包含模型 API Key 与本地设置。",
        "assessments": [
            {
                "id": a.id,
                "scale_id": a.scale_id,
                "scale_version": a.scale_version,
                "answers": a.answers,
                "total_score": a.total_score,
                "max_score": a.max_score,
                "band_label": a.band_label,
                "crisis_flag": a.crisis_flag,
                "created_at": a.created_at.isoformat(),
            }
            for a in assessments
        ],
        "chat_sessions": [
            {
                "id": s.id,
                "title": s.title,
                "created_at": s.created_at.isoformat(),
                "updated_at": s.updated_at.isoformat(),
                "messages": [
                    {
                        "id": m.id,
                        "role": m.role,
                        "content": m.content,
                        "citations": m.citations or [],
                        "grounded": m.grounded,
                        "crisis": m.crisis,
                        "resources": m.resources or [],
                        "created_at": m.created_at.isoformat(),
                    }
                    for m in s.messages
                ],
            }
            for s in sessions
        ],
        "explore_assessments": [
            {
                "id": ea.id,
                "kind": ea.kind,
                "version": ea.version,
                "answers": ea.answers,
                "dimensions": ea.dimensions,
                "summary_label": ea.summary_label,
                "summary_note": ea.summary_note,
                "created_at": ea.created_at.isoformat(),
            }
            for ea in explore_assessments
        ],
        "explore_reflections": [
            {
                "id": er.id,
                "prompt_id": er.prompt_id,
                "text": er.text,
                "assessment_id": er.assessment_id,
                "structured_output": er.structured_output,
                "citations": er.citations or [],
                "crisis": er.crisis,
                "resources": er.resources or [],
                "llm_used": er.llm_used,
                "created_at": er.created_at.isoformat(),
            }
            for er in explore_reflections
        ],
    }


@router.delete("", response_model=DataClearOut)
def clear_all_data(db: Session = Depends(get_db)) -> DataClearOut:
    """按子表 → 父表顺序在同一事务清空全部业务表，保留 settings.local.json。"""
    try:
        chat_messages = int(db.execute(delete(ChatMessage)).rowcount or 0)
        chat_sessions = int(db.execute(delete(ChatSession)).rowcount or 0)
        explore_reflections = int(db.execute(delete(ExploreReflection)).rowcount or 0)
        explore_assessments = int(db.execute(delete(ExploreAssessment)).rowcount or 0)
        assessments = int(db.execute(delete(Assessment)).rowcount or 0)
        db.commit()
    except Exception:
        db.rollback()
        raise

    total = (
        assessments
        + chat_sessions
        + chat_messages
        + explore_assessments
        + explore_reflections
    )
    return DataClearOut(
        assessments=assessments,
        chat_sessions=chat_sessions,
        chat_messages=chat_messages,
        explore_assessments=explore_assessments,
        explore_reflections=explore_reflections,
        total_deleted=total,
    )
