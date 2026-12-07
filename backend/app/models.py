from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, Boolean, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Assessment(Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    scale_id: Mapped[str] = mapped_column(String(32), index=True)
    scale_version: Mapped[str] = mapped_column(String(16))
    answers: Mapped[dict[str, int]] = mapped_column(JSON)
    total_score: Mapped[int]
    max_score: Mapped[int]
    band_label: Mapped[str] = mapped_column(String(32))
    crisis_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    title: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=_utc_now)

    messages: Mapped[list["ChatMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ChatMessage.id",
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_messages_session_id_id", "session_id", "id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("chat_sessions.id"), index=True
    )
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    citations: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    grounded: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    crisis: Mapped[bool] = mapped_column(Boolean, default=False)
    resources: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)

    session: Mapped[ChatSession] = relationship(back_populates="messages")


class ExploreAssessment(Base):
    """M11：动力学启发的维度自查结果（独立建表，不与临床筛查 assessments 混用）。"""

    __tablename__ = "explore_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    version: Mapped[str] = mapped_column(String(16))
    answers: Mapped[dict[str, int]] = mapped_column(JSON)
    dimensions: Mapped[list[dict]] = mapped_column(JSON)
    summary_label: Mapped[str] = mapped_column(String(64))
    summary_note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)


class ExploreReflection(Base):
    """M11：引导式自由书写与结构化反思记录。"""

    __tablename__ = "explore_reflections"

    id: Mapped[int] = mapped_column(primary_key=True)
    prompt_id: Mapped[str] = mapped_column(String(32), index=True)
    text: Mapped[str] = mapped_column(Text)
    assessment_id: Mapped[int | None] = mapped_column(
        ForeignKey("explore_assessments.id", ondelete="SET NULL"),
        nullable=True,
    )
    structured_output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    citations: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    crisis: Mapped[bool] = mapped_column(Boolean, default=False)
    resources: Mapped[list[dict] | None] = mapped_column(JSON, nullable=True)
    llm_used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)
