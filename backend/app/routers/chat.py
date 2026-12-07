import json
from collections.abc import Iterator

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session, sessionmaker

from app.chat.service import ChatService, get_chat_service, to_citation_list
from app.chat.sessions import (
    append_exchange,
    create_session,
    delete_session,
    get_session,
    list_sessions,
    load_history,
    rename_session,
    to_session_detail,
    to_session_out,
)
from app.chat.types import ChatTurn
from app.db import get_db, get_session_factory
from app.llm.errors import LLMError
from app.rag.errors import KnowledgeError
from app.safety import CRISIS_CHAT_RESOURCES, DISCLAIMER
from app.schemas import (
    ChatRequest,
    ChatResponse,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionListOut,
    ChatSessionOut,
    ChatSessionUpdate,
    CrisisResourceOut,
)

router = APIRouter(prefix="/api", tags=["chat"])


def _format_sse(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/chat/sessions", response_model=ChatSessionListOut)
def read_chat_sessions(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ChatSessionListOut:
    items, total = list_sessions(db, limit=limit, offset=offset)
    return ChatSessionListOut(items=items, total=total)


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


@router.patch("/chat/sessions/{session_id}", response_model=ChatSessionOut)
def update_chat_session(
    session_id: str,
    payload: ChatSessionUpdate,
    db: Session = Depends(get_db),
) -> ChatSessionOut:
    try:
        session = rename_session(db, session_id, payload.title)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return to_session_out(db, session)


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


@router.post("/chat/stream")
def chat_stream(
    payload: ChatRequest,
    service: ChatService = Depends(get_chat_service),
    session_factory: sessionmaker[Session] = Depends(get_session_factory),
) -> StreamingResponse:
    """SSE 流式问答：开流前完成校验与检索，流式期间不占 SQLite 连接。"""
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="问题不能为空")

    # 短事务 1：开流前验证会话并读取历史，离开 with 块立即释放连接。
    if payload.session_id:
        with session_factory() as db:
            session = get_session(db, payload.session_id)
            if session is None:
                raise HTTPException(status_code=404, detail="会话不存在")
            history = load_history(db, session.id)
    else:
        history = [
            ChatTurn(role=item.role, content=item.content.strip())
            for item in payload.history
            if item.content.strip()
        ]

    # 开流前执行危机判断与检索，检索异常直接返回 JSON 503。
    try:
        prepared = service.prepare(question, history)
    except KnowledgeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    citations = to_citation_list(prepared.citations)
    citation_dicts = [citation.model_dump() for citation in citations]
    resources = (
        [CrisisResourceOut(name=name, phone=phone) for name, phone in CRISIS_CHAT_RESOURCES]
        if prepared.crisis
        else []
    )
    resource_dicts = [resource.model_dump() for resource in resources]

    def event_generator() -> Iterator[str]:
        yield _format_sse(
            "meta",
            {
                "citations": citation_dicts,
                "grounded": prepared.grounded,
                "crisis": prepared.crisis,
                "resources": resource_dicts,
                "session_id": payload.session_id,
                "disclaimer": DISCLAIMER,
            },
        )

        chunks: list[str] = []
        try:
            for token in service.stream_tokens(prepared):
                chunks.append(token)
                yield _format_sse("delta", {"text": token})
        except GeneratorExit:
            # 客户端断开或点击“停止生成”：不落库，避免留下半轮脏数据。
            return
        except LLMError as exc:
            yield _format_sse("error", {"message": str(exc), "code": "llm_error"})
            return

        final_answer = service.finalize_answer("".join(chunks), prepared)

        # 短事务 2：流正常结束后才开启新事务写入完整一轮对话。
        persisted = False
        if payload.session_id:
            try:
                with session_factory() as db:
                    session = get_session(db, payload.session_id)
                    if session is not None:
                        append_exchange(
                            db,
                            session,
                            question,
                            answer=final_answer,
                            citations=citations,
                            grounded=prepared.grounded,
                            crisis=prepared.crisis,
                            resources=resource_dicts,
                        )
                        persisted = True
            except Exception:
                persisted = False

        yield _format_sse(
            "done",
            {
                "answer": final_answer,
                "citations": citation_dicts,
                "grounded": prepared.grounded,
                "crisis": prepared.crisis,
                "resources": resource_dicts,
                "session_id": payload.session_id,
                "disclaimer": DISCLAIMER,
                "persisted": persisted,
            },
        )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
