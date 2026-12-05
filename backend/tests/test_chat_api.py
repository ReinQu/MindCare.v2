import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.chat.service import ChatService, get_chat_service
from app.db import Base, get_db
from app.main import app
from app.rag.errors import KnowledgeIndexMissingError

from tests.fakes import (
    FailingLLMClient,
    FakeKnowledgeService,
    FakeLLMClient,
    make_hit,
)


class BrokenKnowledgeService:
    def retrieve(self, query: str, top_k: int = 4):
        raise KnowledgeIndexMissingError("知识库索引不存在，请先运行入库脚本")


@pytest.fixture(autouse=True)
def isolated_db(tmp_path):
    """聊天接口现在依赖 get_db；测试绝不能碰真实的 mindcare.db。"""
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

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


@pytest.fixture
def chat_client():
    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient("可以先试试规律作息 [1]。")
    service = ChatService(knowledge, llm)
    app.dependency_overrides[get_chat_service] = lambda: service
    client = TestClient(app)
    try:
        yield client, knowledge, llm
    finally:
        client.close()
        app.dependency_overrides.clear()


def test_chat_returns_answer_and_citations(chat_client) -> None:
    client, _, llm = chat_client

    response = client.post(
        "/api/chat",
        json={
            "question": "晚上睡不着",
            "history": [{"role": "user", "content": "我最近睡不好"}],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["crisis"] is False
    assert body["grounded"] is True
    assert body["answer"]
    assert body["citations"][0]["index"] == 1
    assert body["citations"][0]["title"] == "睡眠与失眠"
    assert body["disclaimer"]
    assert "我最近睡不好" in llm.calls[0][1]["content"]


def test_crisis_question_returns_resources(chat_client) -> None:
    client, knowledge, llm = chat_client

    response = client.post("/api/chat", json={"question": "我不想活了"})

    assert response.status_code == 200
    body = response.json()
    assert body["crisis"] is True
    assert body["grounded"] is False
    assert body["citations"] == []
    assert {item["phone"] for item in body["resources"]} == {"12356", "120", "110"}
    assert knowledge.queries == []
    assert llm.calls == []


@pytest.mark.parametrize("question", ["", "   "])
def test_empty_question_returns_422(chat_client, question: str) -> None:
    client, _, _ = chat_client

    response = client.post("/api/chat", json={"question": question})

    assert response.status_code == 422


def test_missing_question_returns_422(chat_client) -> None:
    client, _, _ = chat_client

    response = client.post("/api/chat", json={})

    assert response.status_code == 422


def test_general_fallback_returns_no_citations() -> None:
    service = ChatService(
        FakeKnowledgeService([make_hit(score=0.2)]),
        FakeLLMClient("这是一般性建议。"),
    )
    app.dependency_overrides[get_chat_service] = lambda: service
    client = TestClient(app)
    try:
        response = client.post("/api/chat", json={"question": "怎么修电脑"})
    finally:
        client.close()
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["grounded"] is False
    assert body["citations"] == []
    assert body["answer"] == "这是一般性建议。"


def test_llm_error_returns_503() -> None:
    service = ChatService(FakeKnowledgeService([make_hit()]), FailingLLMClient())
    app.dependency_overrides[get_chat_service] = lambda: service
    client = TestClient(app)
    try:
        response = client.post("/api/chat", json={"question": "睡不着"})
    finally:
        client.close()
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert "模型" in response.json()["detail"]


def test_missing_index_returns_503() -> None:
    service = ChatService(BrokenKnowledgeService(), FakeLLMClient())
    app.dependency_overrides[get_chat_service] = lambda: service
    client = TestClient(app)
    try:
        response = client.post("/api/chat", json={"question": "睡不着"})
    finally:
        client.close()
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert "入库脚本" in response.json()["detail"]
