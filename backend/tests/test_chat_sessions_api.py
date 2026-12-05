import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.chat.service import ChatService, get_chat_service
from app.db import Base, get_db
from app.main import app

from tests.fakes import FailingLLMClient, FakeKnowledgeService, FakeLLMClient, make_hit


@pytest.fixture
def chat_client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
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
    llm = FakeLLMClient("可以先试试规律作息 [1]。")
    service = ChatService(knowledge, llm)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_chat_service] = lambda: service
    client = TestClient(app)
    try:
        yield client, knowledge, llm
    finally:
        client.close()
        app.dependency_overrides.clear()
        engine.dispose()


def create_session(client: TestClient) -> str:
    response = client.post("/api/chat/sessions", json={})
    assert response.status_code == 201
    return response.json()["id"]


def test_create_get_and_delete_session(chat_client) -> None:
    client, _, _ = chat_client

    session_id = create_session(client)
    detail = client.get(f"/api/chat/sessions/{session_id}")

    assert detail.status_code == 200
    assert detail.json()["message_count"] == 0
    assert detail.json()["messages"] == []

    deleted = client.delete(f"/api/chat/sessions/{session_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/chat/sessions/{session_id}").status_code == 404
    assert client.delete(f"/api/chat/sessions/{session_id}").status_code == 404


def test_chat_persists_and_replays_citations(chat_client) -> None:
    client, _, _ = chat_client
    session_id = create_session(client)

    response = client.post(
        "/api/chat",
        json={"question": "晚上睡不着", "session_id": session_id},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == session_id
    assert body["grounded"] is True
    assert body["citations"][0]["title"] == "睡眠与失眠"

    detail = client.get(f"/api/chat/sessions/{session_id}").json()
    assert detail["message_count"] == 2
    assert detail["title"] == "晚上睡不着"
    user, assistant = detail["messages"]
    assert user["role"] == "user" and user["content"] == "晚上睡不着"
    assert assistant["role"] == "assistant"
    assert assistant["grounded"] is True
    assert assistant["citations"][0]["chunk_id"] == "chunk-1"
    assert assistant["crisis"] is False
    assert assistant["resources"] == []


def test_crisis_is_persisted_without_retrieval_or_llm(chat_client) -> None:
    client, knowledge, llm = chat_client
    session_id = create_session(client)

    response = client.post(
        "/api/chat",
        json={"question": "我不想活了", "session_id": session_id},
    )

    assert response.status_code == 200
    assert response.json()["crisis"] is True
    assert knowledge.queries == []
    assert llm.calls == []

    detail = client.get(f"/api/chat/sessions/{session_id}").json()
    assert detail["message_count"] == 2
    assistant = detail["messages"][1]
    assert assistant["crisis"] is True
    assert assistant["grounded"] is False
    assert {item["phone"] for item in assistant["resources"]} == {"12356", "120", "110"}


def test_unknown_session_returns_404(chat_client) -> None:
    client, _, _ = chat_client

    response = client.post(
        "/api/chat",
        json={"question": "睡不着", "session_id": "not-a-session"},
    )

    assert response.status_code == 404
    assert client.get("/api/chat/sessions/not-a-session").status_code == 404


def test_empty_question_does_not_write(chat_client) -> None:
    client, _, _ = chat_client
    session_id = create_session(client)

    response = client.post(
        "/api/chat",
        json={"question": "   ", "session_id": session_id},
    )

    assert response.status_code == 422
    detail = client.get(f"/api/chat/sessions/{session_id}").json()
    assert detail["message_count"] == 0


def test_llm_failure_does_not_write(chat_client) -> None:
    client, _, _ = chat_client
    session_id = create_session(client)
    failing = ChatService(FakeKnowledgeService([make_hit()]), FailingLLMClient())
    app.dependency_overrides[get_chat_service] = lambda: failing

    response = client.post(
        "/api/chat",
        json={"question": "睡不着", "session_id": session_id},
    )

    assert response.status_code == 503
    detail = client.get(f"/api/chat/sessions/{session_id}").json()
    assert detail["message_count"] == 0


def test_chat_without_session_id_is_not_persisted(chat_client) -> None:
    client, _, _ = chat_client

    response = client.post("/api/chat", json={"question": "睡不着"})

    assert response.status_code == 200
    assert response.json()["session_id"] is None


def test_session_history_wins_over_request_history(chat_client) -> None:
    client, _, llm = chat_client
    session_id = create_session(client)
    client.post("/api/chat", json={"question": "第一轮问题", "session_id": session_id})

    client.post(
        "/api/chat",
        json={
            "question": "第二轮问题",
            "session_id": session_id,
            "history": [{"role": "user", "content": "伪造的历史"}],
        },
    )

    prompt = llm.calls[-1][1]["content"]
    assert "第一轮问题" in prompt
    assert "伪造的历史" not in prompt


def test_history_is_trimmed_to_twelve_messages(chat_client) -> None:
    client, _, llm = chat_client
    session_id = create_session(client)

    # 第 8 轮发送前，库里已有 14 条消息；load_history 只取最后 12 条。
    for index in range(8):
        response = client.post(
            "/api/chat",
            json={"question": f"第{index + 1}轮问题", "session_id": session_id},
        )
        assert response.status_code == 200

    prompt = llm.calls[-1][1]["content"]
    assert "第1轮问题" not in prompt
    assert "第2轮问题" in prompt
