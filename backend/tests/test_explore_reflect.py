import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db
from app.explore.reflect import (
    ExploreReflectionService,
    ReflectionGuardrailError,
    get_explore_reflection_service,
    get_reflection_prompt,
    parse_and_validate_reflection,
)
from app.main import app

from tests.fakes import FailingLLMClient, FakeKnowledgeService, make_hit


class _SequenceLLMClient:
    """按顺序吐出预设回复，用于测试“首次违规 → 带错自纠重试 → 成功/降级”路径。"""

    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.calls: list[list[dict[str, str]]] = []

    def complete(self, messages, *, temperature: float = 0.3) -> str:
        self.calls.append(messages)
        idx = min(len(self.calls) - 1, len(self._replies) - 1)
        return self._replies[idx]

    def stream(self, messages, *, temperature: float = 0.3):
        yield self.complete(messages, temperature=temperature)


VALID_JSON = json.dumps(
    {
        "empathy_ack": "听起来那一刻你心里一下子紧了起来，感到很委屈又有点手足无措。",
        "observations": [
            "也许当时立刻沉默下来，是你在帮自己先稳住情绪 [1] [9]。",
            "可以留意一下，这种熟悉的感觉是不是常在担心被否定时冒出来。",
        ],
        "micro_experiment": "下次遇到类似场面时，先慢呼气 3 次，再决定要不要立刻回应。",
        "open_question": "如果此刻回头看，当时你最希望被对方听见的是哪一句？",
        "support_note": "如果这种困扰持续影响睡眠，也可以找信任的人或 12356 聊一聊。",
    },
    ensure_ascii=False,
)


def test_parse_reflection_strips_code_fence_and_out_of_range_citation() -> None:
    fenced = f"好的，这是我的反思：\n```json\n{VALID_JSON}\n```"
    payload = parse_and_validate_reflection(fenced, max_citations=1)

    assert "[1]" in payload.observations[0]
    assert "[9]" not in payload.observations[0]
    assert len(payload.observations) == 2


def test_parse_reflection_blocks_forbidden_diagnostic_and_psychodynamic_terms() -> None:
    bad_json = json.dumps(
        {
            "empathy_ack": "听起来你很难受。",
            "observations": ["这说明你的潜意识里在逃避，可能是抑郁症。"],
            "micro_experiment": "今晚早点休息，明天再看看感受。",
            "open_question": "你现在感觉怎么样？",
        },
        ensure_ascii=False,
    )
    with pytest.raises(ReflectionGuardrailError, match="内容安全护栏"):
        parse_and_validate_reflection(bad_json, max_citations=0)


def test_service_retries_once_after_guardrail_failure_and_succeeds() -> None:
    bad_first = json.dumps(
        {
            "empathy_ack": "你很不容易。",
            "observations": ["你是回避型，这是童年创伤导致的。"],
            "micro_experiment": "先深呼吸三次再说话。",
            "open_question": "你怎么看？",
        },
        ensure_ascii=False,
    )
    llm = _SequenceLLMClient([bad_first, VALID_JSON])
    service = ExploreReflectionService(FakeKnowledgeService([make_hit()]), llm)
    card = get_reflection_prompt("protection")
    assert card is not None

    result = service.reflect(card, "刚才对方语气有点冷，我立刻不想说话了。")

    assert result.llm_used is True
    assert result.crisis is False
    assert len(llm.calls) == 2
    assert "未通过校验" in llm.calls[1][-1]["content"]


def test_service_falls_back_safely_when_retries_exhausted_or_llm_errors() -> None:
    card = get_reflection_prompt("trigger")
    assert card is not None

    bad_llm = _SequenceLLMClient(["not json at all", "still broken"])
    svc_bad = ExploreReflectionService(FakeKnowledgeService([make_hit()]), bad_llm)
    res_bad = svc_bad.reflect(card, "今天被点名批评，心里堵了一整天。")
    assert res_bad.llm_used is False
    assert len(bad_llm.calls) == 2
    assert len(res_bad.structured_output.observations) >= 1

    svc_err = ExploreReflectionService(FakeKnowledgeService([make_hit()]), FailingLLMClient())
    res_err = svc_err.reflect(card, "今天被点名批评，心里堵了一整天。")
    assert res_err.llm_used is False
    assert res_err.structured_output.micro_experiment


def test_service_crisis_skips_retrieval_and_llm() -> None:
    knowledge = FakeKnowledgeService([make_hit()])
    llm = _SequenceLLMClient([VALID_JSON])
    service = ExploreReflectionService(knowledge, llm)
    card = get_reflection_prompt("trigger")
    assert card is not None

    result = service.reflect(card, "我觉得活着没意思，不想活了。")

    assert result.crisis is True
    assert result.llm_used is False
    assert knowledge.queries == []
    assert llm.calls == []
    assert "12356" in result.structured_output.empathy_ack


@pytest.fixture
def reflect_api_env(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'reflect_test.db'}",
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
    llm = _SequenceLLMClient([VALID_JSON])
    service = ExploreReflectionService(knowledge, llm)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_explore_reflection_service] = lambda: service
    client = TestClient(app)
    try:
        yield client, knowledge, llm
    finally:
        client.close()
        app.dependency_overrides.clear()
        engine.dispose()


def test_reflection_api_prompts_context_link_list_and_delete(reflect_api_env) -> None:
    client, _, llm = reflect_api_env

    prompts = client.get("/api/explore/prompts")
    assert prompts.status_code == 200
    assert [p["id"] for p in prompts.json()] == ["trigger", "protection", "next_step"]

    # 先创建一条维度自查记录用于可选上下文联动
    assessment = client.post(
        "/api/explore/assessments",
        json={"kind": "attachment", "answers": {f"a{i}": 4 for i in range(1, 13)}},
    ).json()

    created = client.post(
        "/api/explore/reflections",
        json={
            "prompt_id": "protection",
            "text": "好朋友没回我消息，我就开始自己生闷气。",
            "assessment_id": assessment["id"],
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["llm_used"] is True
    assert body["crisis"] is False
    assert body["assessment_id"] == assessment["id"]
    assert body["structured_output"]["open_question"]
    assert "自查摘要" in llm.calls[0][1]["content"]

    # 危机书写走前置拦截，照常落库并带 12356/120/110
    crisis_resp = client.post(
        "/api/explore/reflections",
        json={"prompt_id": "trigger", "text": "我不想活了"},
    )
    assert crisis_resp.status_code == 201
    assert crisis_resp.json()["crisis"] is True
    assert {r["phone"] for r in crisis_resp.json()["resources"]} == {"12356", "120", "110"}

    # 列表与删除
    listed = client.get("/api/explore/reflections")
    assert listed.status_code == 200
    assert listed.json()["total"] == 2

    deleted = client.delete(f"/api/explore/reflections/{body['id']}")
    assert deleted.status_code == 204
    assert client.delete(f"/api/explore/reflections/{body['id']}").status_code == 404

    # 参数校验
    assert (
        client.post(
            "/api/explore/reflections",
            json={"prompt_id": "unknown", "text": "内容"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/explore/reflections",
            json={"prompt_id": "trigger", "text": "内容", "assessment_id": 9999},
        ).status_code
        == 404
    )
