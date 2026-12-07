"""问答会话的持久化。

路由层负责 HTTP 与会话生命周期，ChatService 只负责「安全 → 检索 → LLM」，
两边通过这里读写 SQLite，避免把数据库依赖带进 147 个已有测试。
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.chat.types import ChatTurn
from app.models import ChatMessage, ChatSession
from app.schemas import (
    ChatMessageOut,
    ChatSessionDetail,
    ChatSessionOut,
    CitationOut,
    CrisisResourceOut,
)

TITLE_MAX_LENGTH = 30


def create_session(db: Session, title: str | None = None) -> ChatSession:
    cleaned = title.strip()[:80] if title else None
    session = ChatSession(title=cleaned or None)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def get_session(db: Session, session_id: str) -> ChatSession | None:
    return db.get(ChatSession, session_id)


def list_sessions(
    db: Session,
    *,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[ChatSessionOut], int]:
    """按最近活跃时间倒序列出会话，用单条聚合查询统计消息数避免 N+1。"""
    total = db.scalar(select(func.count()).select_from(ChatSession)) or 0
    statement = (
        select(ChatSession, func.count(ChatMessage.id).label("message_count"))
        .outerjoin(ChatMessage, ChatMessage.session_id == ChatSession.id)
        .group_by(ChatSession.id)
        .order_by(ChatSession.updated_at.desc(), ChatSession.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    rows = db.execute(statement).all()
    items = [
        ChatSessionOut(
            id=session.id,
            title=session.title,
            created_at=session.created_at,
            updated_at=session.updated_at,
            message_count=int(message_count or 0),
        )
        for session, message_count in rows
    ]
    return items, total


def rename_session(db: Session, session_id: str, title: str) -> ChatSession | None:
    session = get_session(db, session_id)
    if session is None:
        return None
    cleaned = title.strip()[:80]
    if not cleaned:
        raise ValueError("会话标题不能为空")
    session.title = cleaned
    session.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(session)
    return session


def load_history(db: Session, session_id: str, limit: int = 12) -> list[ChatTurn]:
    """取最近 limit 条，再按时间正序返回，保证 prompt 里的对话顺序正确。"""
    statement = (
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
    )
    rows = list(db.scalars(statement))
    return [
        ChatTurn(role=row.role, content=row.content)
        for row in reversed(rows)
        if row.role in {"user", "assistant"} and row.content.strip()
    ]


def append_exchange(
    db: Session,
    session: ChatSession,
    question: str,
    *,
    answer: str,
    citations: Sequence[CitationOut],
    grounded: bool,
    crisis: bool,
    resources: Sequence[dict[str, str]],
) -> None:
    """一次事务写入 user + assistant，避免只落半轮对话。"""
    if not session.title:
        session.title = question.strip()[:TITLE_MAX_LENGTH] or None

    citation_dicts = [citation.model_dump() for citation in citations]
    resource_dicts = [dict(resource) for resource in resources]
    now = datetime.now(timezone.utc)

    db.add_all(
        [
            ChatMessage(
                session_id=session.id,
                role="user",
                content=question,
                grounded=None,
                crisis=False,
            ),
            ChatMessage(
                session_id=session.id,
                role="assistant",
                content=answer,
                citations=citation_dicts,
                grounded=grounded,
                crisis=crisis,
                resources=resource_dicts,
            ),
        ]
    )
    session.updated_at = now
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise


def delete_session(db: Session, session_id: str) -> bool:
    session = get_session(db, session_id)
    if session is None:
        return False
    # relationship 上的 delete-orphan 会一并删除消息；不依赖 SQLite 外键开关。
    db.delete(session)
    db.commit()
    return True


def to_message_out(message: ChatMessage) -> ChatMessageOut:
    return ChatMessageOut(
        id=message.id,
        role=message.role,
        content=message.content,
        citations=[CitationOut(**item) for item in (message.citations or [])],
        grounded=message.grounded,
        crisis=message.crisis,
        resources=[CrisisResourceOut(**item) for item in (message.resources or [])],
        created_at=message.created_at,
    )


def to_session_out(db: Session, session: ChatSession) -> ChatSessionOut:
    count = db.scalar(
        select(func.count())
        .select_from(ChatMessage)
        .where(ChatMessage.session_id == session.id)
    )
    return ChatSessionOut(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=count or 0,
    )


def to_session_detail(session: ChatSession) -> ChatSessionDetail:
    messages = [to_message_out(message) for message in session.messages]
    return ChatSessionDetail(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=len(messages),
        messages=messages,
    )
