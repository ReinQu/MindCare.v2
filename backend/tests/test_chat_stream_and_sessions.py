import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.chat.service import ChatService, get_chat_service
from app.db import Base, get_db, get_session_factory
from app.llm.errors import LLMError
from app.main import app
from app.rag.errors import KnowledgeIndexMissingError
from app.routers import chat as chat_router
from app.schemas import ChatRequest

from tests.fakes import FakeKnowledgeService, FakeLLMClient, make_hit


def _parse_sse(raw_text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw_text.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
        events.append((event_name, json.loads("\n".join(data_lines))))
    return events


class _MidFailLLMClient:
    def complete(self, messages, *, temperature: float = 0.3) -> str:
        raise LLMError("complete failed")

    def stream(self, messages, *, temperature: float = 0.3):
        yield "前半句"
        raise LLMError("流式中断")


class _BrokenKnowledgeService:
    def retrieve(self, query: str, top_k: int = 4):
        raise KnowledgeIndexMissingError("知识库索引不存在")


@pytest.fixture
def stream_env(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'stream_test.db'}",
        connect_args={"check_same_thread": False},
    )
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient("**可以先试试**规律作息 [1] [9]。")
    service = ChatService(knowledge, llm)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_session_factory] = lambda: testing_session
    app.dependency_overrides[get_chat_service] = lambda: service

    client = TestClient(app)
    try:
        yield client, testing_session, knowledge, llm
    finally:
        client.close()
        app.dependency_overrides.clear()
        engine.dispose()


def test_stream_chat_success_cleans_and_persists(stream_env) -> None:
    client, _, _, _ = stream_env
    session_id = client.post("/api/chat/sessions", json={}).json()["id"]

    resp = client.post(
        "/api/chat/stream",
        json={"question": "晚上睡不着", "session_id": session_id},
    )

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/event-stream")
    assert resp.headers["x-accel-buffering"] == "no"
    assert resp.headers["cache-control"] == "no-cache"

    events = _parse_sse(resp.text)
    assert events[0][0] == "meta"
    assert events[0][1]["grounded"] is True
    assert events[0][1]["crisis"] is False
    assert events[0][1]["citations"][0]["title"] == "睡眠与失眠"

    deltas = [data["text"] for name, data in events if name == "delta"]
    assert len(deltas) >= 2
    assert "".join(deltas) == "**可以先试试**规律作息 [1] [9]。"

    assert events[-1][0] == "done"
    done_data = events[-1][1]
    assert done_data["persisted"] is True
    assert "**" not in done_data["answer"]
    assert "[9]" not in done_data["answer"]
    assert "[1]" not in done_data["answer"]

    detail = client.get(f"/api/chat/sessions/{session_id}").json()
    assert detail["message_count"] == 2
    assert detail["title"] == "晚上睡不着"


def test_stream_crisis_skips_retrieval_and_llm_and_persists(stream_env) -> None:
    client, _, knowledge, llm = stream_env
    session_id = client.post("/api/chat/sessions", json={}).json()["id"]

    resp = client.post(
        "/api/chat/stream",
        json={"question": "我不想活了", "session_id": session_id},
    )

    assert resp.status_code == 200
    events = _parse_sse(resp.text)
    assert events[0][0] == "meta"
    assert events[0][1]["crisis"] is True
    assert {item["phone"] for item in events[0][1]["resources"]} == {"12356", "120", "110"}
    assert [name for name, _ in events] == ["meta", "delta", "done"]
    assert events[-1][1]["persisted"] is True
    assert knowledge.queries == []
    assert llm.calls == []

    detail = client.get(f"/api/chat/sessions/{session_id}").json()
    assert detail["message_count"] == 2
    assert detail["messages"][1]["crisis"] is True


def test_stream_pre_flight_errors_return_json_status(stream_env) -> None:
    client, _, _, _ = stream_env

    assert client.post("/api/chat/stream", json={"question": "   "}).status_code == 422
    assert (
        client.post(
            "/api/chat/stream",
            json={"question": "睡不着", "session_id": "missing-id"},
        ).status_code
        == 404
    )

    broken_service = ChatService(_BrokenKnowledgeService(), FakeLLMClient())
    app.dependency_overrides[get_chat_service] = lambda: broken_service
    assert client.post("/api/chat/stream", json={"question": "睡不着"}).status_code == 503


def test_stream_mid_llm_error_emits_error_and_does_not_persist(stream_env) -> None:
    client, _, _, _ = stream_env
    session_id = client.post("/api/chat/sessions", json={}).json()["id"]

    failing_service = ChatService(FakeKnowledgeService([make_hit()]), _MidFailLLMClient())
    app.dependency_overrides[get_chat_service] = lambda: failing_service

    resp = client.post(
        "/api/chat/stream",
        json={"question": "睡不着", "session_id": session_id},
    )

    assert resp.status_code == 200
    events = _parse_sse(resp.text)
    assert [name for name, _ in events] == ["meta", "delta", "error"]
    assert events[1][1]["text"] == "前半句"
    assert events[2][1]["code"] == "llm_error"

    detail = client.get(f"/api/chat/sessions/{session_id}").json()
    assert detail["message_count"] == 0


def test_stream_client_abort_does_not_persist(stream_env) -> None:
    client, testing_session, _, _ = stream_env
    session_id = client.post("/api/chat/sessions", json={}).json()["id"]

    service = ChatService(FakeKnowledgeService([make_hit()]), FakeLLMClient("一二三四五六七八九十"))
    streaming_resp = chat_router.chat_stream(
        ChatRequest(question="睡不着", session_id=session_id),
        service=service,
        session_factory=testing_session,
    )

    async def _consume_and_abort() -> tuple[str, str]:
        gen = streaming_resp.body_iterator
        first = await anext(gen)
        second = await anext(gen)
        await gen.aclose()
        return str(first), str(second)

    first, second = asyncio.run(_consume_and_abort())
    assert "event: meta" in first
    assert "event: delta" in second

    detail = client.get(f"/api/chat/sessions/{session_id}").json()
    assert detail["message_count"] == 0


def test_stream_persist_failure_sets_persisted_false_but_keeps_answer(
    stream_env, monkeypatch
) -> None:
    client, _, _, _ = stream_env
    session_id = client.post("/api/chat/sessions", json={}).json()["id"]

    def broken_append(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(chat_router, "append_exchange", broken_append)

    resp = client.post(
        "/api/chat/stream",
        json={"question": "睡不着", "session_id": session_id},
    )

    assert resp.status_code == 200
    events = _parse_sse(resp.text)
    assert events[-1][0] == "done"
    assert events[-1][1]["persisted"] is False
    assert "规律作息" in events[-1][1]["answer"]


def test_chat_service_hot_reloads_llm_via_provider() -> None:
    active = [FakeLLMClient("来自模型 A")]
    service = ChatService(FakeKnowledgeService([make_hit()]), llm_provider=lambda: active[0])

    first = service.answer("睡不着", [])
    assert first.answer == "来自模型 A"

    active[0] = FakeLLMClient("来自模型 B")
    second = service.answer("睡不着", [])
    assert second.answer == "来自模型 B"


def test_list_and_rename_chat_sessions(stream_env) -> None:
    client, _, _, _ = stream_env
    s1 = client.post("/api/chat/sessions", json={"title": "第一个对话"}).json()["id"]
    s2 = client.post("/api/chat/sessions", json={}).json()["id"]

    # 给 s1 发一条消息使其 updated_at 更新到最新，并增加消息数
    client.post("/api/chat", json={"question": "最近压力大", "session_id": s1})

    listing = client.get("/api/chat/sessions")
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [s1, s2]
    assert body["items"][0]["message_count"] == 2
    assert body["items"][1]["message_count"] == 0

    renamed = client.patch(f"/api/chat/sessions/{s2}", json={"title": "  睡眠整理  "})
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "睡眠整理"

    assert client.patch(f"/api/chat/sessions/{s2}", json={"title": "   "}).status_code == 422
    assert client.patch("/api/chat/sessions/missing", json={"title": "新标题"}).status_code == 404
