import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.interpret import (
    AssessmentNotFoundError,
    InterpretResult,
    InterpretService,
)
from app.main import app
from app.models import Assessment
from app.rag.errors import KnowledgeIndexMissingError
from app.reports import build_report
from app.routers.assessments import get_interpret_service
from app.scales import get_scale

from tests.fakes import (
    FailingLLMClient,
    FakeKnowledgeService,
    FakeLLMClient,
    make_hit,
)


class BrokenKnowledgeService:
    def retrieve(self, query: str, top_k: int = 4):
        raise KnowledgeIndexMissingError("知识库索引不存在，请先运行入库脚本")


@pytest.fixture
def db(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def create_assessment(db, *, crisis: bool = False) -> Assessment:
    record = Assessment(
        scale_id="phq9",
        scale_version="1.0",
        answers={},
        total_score=10,
        max_score=27,
        band_label="中度",
        crisis_flag=crisis,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def rule_report():
    return build_report(
        get_scale("phq9"),
        total_score=10,
        max_score=27,
        band_label="中度",
        crisis_flag=False,
    )


def test_interpret_uses_rag_and_llm(db) -> None:
    record = create_assessment(db)
    knowledge = FakeKnowledgeService([make_hit(title="压力与睡眠", section="可以怎么做")])
    llm = FakeLLMClient("从资料 [1] 来看，可以先从规律作息开始。")
    service = InterpretService(db, knowledge, llm)

    result = service.interpret(record.id)

    assert result.llm_used is True
    assert result.crisis is False
    assert result.citations == knowledge.hits
    assert knowledge.queries
    assert "中度" in knowledge.queries[0][0]
    assert "[1] 压力与睡眠 / 可以怎么做" in llm.calls[0][1]["content"]
    assert "[1]" in result.interpretation


def test_crisis_assessment_skips_rag_and_llm(db) -> None:
    record = create_assessment(db, crisis=True)
    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient()
    service = InterpretService(db, knowledge, llm)

    result = service.interpret(record.id)

    assert result.crisis is True
    assert result.llm_used is False
    assert result.citations == []
    assert knowledge.queries == []
    assert llm.calls == []


def test_no_hits_falls_back_to_rule_report(db) -> None:
    record = create_assessment(db)
    knowledge = FakeKnowledgeService([])
    llm = FakeLLMClient()
    service = InterpretService(db, knowledge, llm)

    result = service.interpret(record.id)

    assert result.llm_used is False
    assert result.interpretation == rule_report().interpretation
    assert llm.calls == []


def test_llm_failure_falls_back_to_rule_report(db) -> None:
    record = create_assessment(db)
    knowledge = FakeKnowledgeService([make_hit()])
    service = InterpretService(db, knowledge, FailingLLMClient())

    result = service.interpret(record.id)

    assert result.llm_used is False
    assert result.interpretation == rule_report().interpretation


def test_knowledge_failure_falls_back_to_rule_report(db) -> None:
    record = create_assessment(db)
    llm = FakeLLMClient()
    service = InterpretService(db, BrokenKnowledgeService(), llm)

    result = service.interpret(record.id)

    assert result.llm_used is False
    assert result.interpretation == rule_report().interpretation
    assert llm.calls == []


def test_missing_assessment_raises(db) -> None:
    service = InterpretService(db, FakeKnowledgeService(), FakeLLMClient())

    with pytest.raises(AssessmentNotFoundError):
        service.interpret(999)


class FakeInterpretService:
    def interpret(self, assessment_id: int) -> InterpretResult:
        if assessment_id == 404:
            raise AssessmentNotFoundError("测评不存在: 404")
        return InterpretResult(
            interpretation="AI 解读 [1]",
            citations=[make_hit()],
            crisis=False,
            llm_used=True,
        )


def test_interpret_api_returns_citations() -> None:
    app.dependency_overrides[get_interpret_service] = lambda: FakeInterpretService()
    client = TestClient(app)
    try:
        response = client.post("/api/assessments/1/interpret")
    finally:
        client.close()
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["llm_used"] is True
    assert body["citations"][0]["index"] == 1
    assert body["disclaimer"]


def test_interpret_api_missing_assessment_returns_404() -> None:
    app.dependency_overrides[get_interpret_service] = lambda: FakeInterpretService()
    client = TestClient(app)
    try:
        response = client.post("/api/assessments/404/interpret")
    finally:
        client.close()
        app.dependency_overrides.clear()

    assert response.status_code == 404
