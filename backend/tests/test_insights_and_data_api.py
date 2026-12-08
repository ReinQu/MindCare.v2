import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.chat.service import ChatService, get_chat_service
from app.db import Base, get_db
from app.explore.reflect import ExploreReflectionService, get_explore_reflection_service
from app.llm.client import get_llm_client
from app.main import app
from app.rag.service import get_knowledge_service
from app.routers.settings import get_local_config_path

from tests.fakes import FakeKnowledgeService, FakeLLMClient, make_hit


@pytest.fixture
def m10_env(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'm10_test.db'}",
        connect_args={"check_same_thread": False},
    )
    testing_session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base.metadata.create_all(bind=engine)

    local_cfg = tmp_path / "settings.local.json"
    monkeypatch.setenv("SETTINGS_LOCAL_PATH", str(local_cfg))

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient("测试回复")
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_chat_service] = lambda: ChatService(knowledge, llm)
    app.dependency_overrides[get_explore_reflection_service] = (
        lambda: ExploreReflectionService(knowledge, llm)
    )
    app.dependency_overrides[get_knowledge_service] = lambda: knowledge
    app.dependency_overrides[get_llm_client] = lambda: llm
    app.dependency_overrides[get_local_config_path] = lambda: local_cfg

    client = TestClient(app)
    try:
        yield client, local_cfg
    finally:
        client.close()
        app.dependency_overrides.clear()
        engine.dispose()


def _phq9_answers(score_each: int) -> dict[str, int]:
    return {f"q{i}": score_each for i in range(1, 10)}


def test_trend_empty_single_and_multi_points(m10_env) -> None:
    client, _ = m10_env

    # 未知量表 404
    assert client.get("/api/insights/trend?scale_id=nope").status_code == 404

    # 0 条记录 -> insufficient
    empty = client.get("/api/insights/trend?scale_id=phq9").json()
    assert empty["summary"]["count"] == 0
    assert empty["summary"]["direction"] == "insufficient"
    assert [line["score"] for line in empty["reference_lines"]] == [5, 10, 15, 20]

    # 1 条记录 -> 仍为 insufficient
    client.post("/api/assessments", json={"scale_id": "phq9", "answers": _phq9_answers(2)})
    one = client.get("/api/insights/trend?scale_id=phq9").json()
    assert one["summary"]["count"] == 1
    assert one["summary"]["latest_score"] == 18
    assert one["summary"]["direction"] == "insufficient"

    # 第 2 条分数下降 (18 -> 9) -> improved, delta = -9
    client.post("/api/assessments", json={"scale_id": "phq9", "answers": _phq9_answers(1)})
    two = client.get("/api/insights/trend?scale_id=phq9").json()
    assert [p["total_score"] for p in two["points"]] == [18, 9]
    assert two["summary"]["delta"] == -9
    assert two["summary"]["direction"] == "improved"

    # 第 3 条分数持平 (9 -> 9) -> stable
    client.post("/api/assessments", json={"scale_id": "phq9", "answers": _phq9_answers(1)})
    three = client.get("/api/insights/trend?scale_id=phq9").json()
    assert three["summary"]["delta"] == 0
    assert three["summary"]["direction"] == "stable"

    # 第 4 条分数上升 (9 -> 18) -> worsened
    client.post("/api/assessments", json={"scale_id": "phq9", "answers": _phq9_answers(2)})
    four = client.get("/api/insights/trend?scale_id=phq9").json()
    assert four["summary"]["delta"] == 9
    assert four["summary"]["direction"] == "worsened"


def test_export_and_clear_all_data_preserves_local_settings(m10_env) -> None:
    client, local_cfg = m10_env
    secret_key = "sk-keep-me-secret-5555"

    # 先写入本地模型设置（含 API Key）
    client.put(
        "/api/settings/llm",
        json={
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com/v1",
            "model": "deepseek-chat",
            "api_key": secret_key,
        },
    )
    assert local_cfg.exists()

    # 造齐 5 张表的业务数据
    client.post("/api/assessments", json={"scale_id": "phq9", "answers": _phq9_answers(1)})
    sid = client.post("/api/chat/sessions", json={"title": "测试会话"}).json()["id"]
    client.post("/api/chat", json={"question": "睡不着", "session_id": sid})
    ea = client.post(
        "/api/explore/assessments",
        json={"kind": "attachment", "answers": {f"a{i}": 3 for i in range(1, 13)}},
    ).json()
    client.post(
        "/api/explore/reflections",
        json={"prompt_id": "trigger", "text": "有点紧张", "assessment_id": ea["id"]},
    )

    # 导出全量 JSON：包含 4 大业务区块且绝不含 API Key
    export_resp = client.get("/api/data/export")
    assert export_resp.status_code == 200
    assert secret_key not in export_resp.text
    exported = export_resp.json()
    assert exported["schema_version"] == "2.0"
    assert len(exported["assessments"]) == 1
    assert len(exported["chat_sessions"]) == 1
    assert len(exported["chat_sessions"][0]["messages"]) == 2
    assert len(exported["explore_assessments"]) == 1
    assert len(exported["explore_reflections"]) == 1

    # 一键清空业务数据
    cleared = client.delete("/api/data")
    assert cleared.status_code == 200
    counts = cleared.json()
    assert counts["assessments"] == 1
    assert counts["chat_sessions"] == 1
    assert counts["chat_messages"] == 2
    assert counts["explore_assessments"] == 1
    assert counts["explore_reflections"] == 1
    assert counts["total_deleted"] == 6

    # 再次导出全部为空，但 settings.local.json 完好保留
    after = client.get("/api/data/export").json()
    assert after["assessments"] == []
    assert after["chat_sessions"] == []
    assert after["explore_assessments"] == []
    assert after["explore_reflections"] == []
    assert local_cfg.exists()
    assert client.get("/api/settings/llm").json()["has_api_key"] is True


def test_trend_analysis_rules_and_ai_endpoint(m10_env) -> None:
    client, _ = m10_env

    # 少于 2 条时 analysis 为 None，AI 分析返回 400
    assert client.get("/api/insights/trend?scale_id=phq9").json()["analysis"] is None
    assert client.post("/api/insights/trend/ai-analysis", json={"scale_id": "phq9"}).status_code == 400

    # 第 1 次：13 分且第 9 题 > 0（含危机红点）
    first = {f"q{i}": 1 for i in range(1, 10)}
    first["q1"] = 3
    first["q2"] = 3
    client.post("/api/assessments", json={"scale_id": "phq9", "answers": first})

    # 第 2 次：3 分且无危机（明显改善并回到低负荷）
    second = {f"q{i}": 0 for i in range(1, 10)}
    second["q1"] = 1
    second["q2"] = 1
    second["q3"] = 1
    client.post("/api/assessments", json={"scale_id": "phq9", "answers": second})

    trend = client.get("/api/insights/trend?scale_id=phq9").json()
    analysis = trend["analysis"]
    assert analysis is not None
    assert analysis["level"] == "calm"
    assert "低负荷" in analysis["headline"]
    assert len(analysis["suggestions"]) >= 2
    assert analysis["crisis_reminder"] is not None
    assert "12356" in analysis["crisis_reminder"]

    # 正常走势下按需调用 AI 深度分析，清洗正文 [1] 且保留参考资料
    llm_mock = FakeLLMClient("**整体明显回落**[1]，继续保持规律作息。")
    app.dependency_overrides[get_llm_client] = lambda: llm_mock
    ai_resp = client.post("/api/insights/trend/ai-analysis", json={"scale_id": "phq9"})
    assert ai_resp.status_code == 200
    ai_body = ai_resp.json()
    assert ai_body["llm_used"] is True
    assert ai_body["crisis"] is False
    assert "**" not in ai_body["analysis"]
    assert "[1]" not in ai_body["analysis"]
    assert len(ai_body["citations"]) == 1
    assert len(llm_mock.calls) == 1

    # 第 3 次：最近一次触发危机红点 -> 规则分析为 priority，AI 接口阻断不调 LLM
    crisis_ans = {f"q{i}": 1 for i in range(1, 10)}
    client.post("/api/assessments", json={"scale_id": "phq9", "answers": crisis_ans})
    crisis_trend = client.get("/api/insights/trend?scale_id=phq9").json()
    assert crisis_trend["analysis"]["level"] == "priority"

    llm_should_not_call = FakeLLMClient("不该被调用")
    app.dependency_overrides[get_llm_client] = lambda: llm_should_not_call
    crisis_ai = client.post("/api/insights/trend/ai-analysis", json={"scale_id": "phq9"}).json()
    assert crisis_ai["crisis"] is True
    assert crisis_ai["llm_used"] is False
    assert "12356" in crisis_ai["analysis"]
    assert len(llm_should_not_call.calls) == 0
