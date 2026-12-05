from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.chat.service import ChatService, get_chat_service, to_citation_list
from app.chat.sessions import (
    append_exchange,
    create_session,
    delete_session,
    get_session,
    load_history,
    to_session_detail,
    to_session_out,
)
from app.chat.types import ChatTurn
from app.db import get_db
from app.llm.errors import LLMError
from app.rag.errors import KnowledgeError
from app.safety import CRISIS_CHAT_RESOURCES, DISCLAIMER
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionOut,
    CrisisResourceOut,
)

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat/sessions", response_model=ChatSessionOut, status_code=201)
def create_chat_session(
    payload: ChatSessionCreate | None = None,
    db: Session = Depends(get_db),
) -> ChatSessionOut:
    session = create_session(db, payload.title if payload else None)
    return to_session_out(db, session)


@router.get("/chat/sessions/{session_id}", response_model=ChatSessionDetail)
def read_chat_session(
    session_id: str,
    db: Session = Depends(get_db),
) -> ChatSessionDetail:
    session = get_session(db, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return to_session_detail(session)


@router.delete("/chat/sessions/{session_id}", status_code=204)
def remove_chat_session(
    session_id: str,
    db: Session = Depends(get_db),
) -> Response:
    if not delete_session(db, session_id):
        raise HTTPException(status_code=404, detail="会话不存在")
    return Response(status_code=204)


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="问题不能为空")

    session = None
    if payload.session_id:
        session = get_session(db, payload.session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="会话不存在")
        # 有会话时以数据库为准，避免前端 history 与持久化记录分叉。
        history = load_history(db, session.id)
    else:
        history = [
            ChatTurn(role=item.role, content=item.content.strip())
            for item in payload.history
            if item.content.strip()
        ]

    try:
        result = service.answer(question, history)
    except LLMError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except KnowledgeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    citations = to_citation_list(result.citations)
    resources = (
        [CrisisResourceOut(name=name, phone=phone) for name, phone in CRISIS_CHAT_RESOURCES]
        if result.crisis
        else []
    )

    if session is not None:
        # 只有模型成功返回才落库，失败时数据库里不会出现半轮对话。
        append_exchange(
            db,
            session,
            question,
            answer=result.answer,
            citations=citations,
            grounded=result.grounded,
            crisis=result.crisis,
            resources=[resource.model_dump() for resource in resources],
        )

    return ChatResponse(
        answer=result.answer,
        citations=citations,
        crisis=result.crisis,
        grounded=result.grounded,
        resources=resources,
        disclaimer=DISCLAIMER,
        session_id=payload.session_id,
    )
