import json

from evals.dataset import EvalCase
from evals.runner import run_all, run_case, run_retrieval_only
from tests.fakes import FailingLLMClient, FakeKnowledgeService, FakeLLMClient, make_hit


def make_case(**overrides) -> EvalCase:
    base = {
        "id": "case-1",
        "question": "晚上睡不着",
        "category": "sleep_stress",
        "expected_sources": ("sleep.md",),
        "expect_grounded": True,
        "crisis": False,
        "history": (),
        "expected_resources": (),
        "notes": "",
    }
    base.update(overrides)
    return EvalCase(**base)


def test_grounded_case_records_hits_and_citations() -> None:
    result = run_case(
        FakeKnowledgeService([make_hit(score=0.8)]),
        FakeLLMClient("可以先试试规律作息 [1]。"),
        make_case(),
        min_score=0.55,
    )

    assert result["status"] == "ok"
    assert result["grounded"] is True
    assert result["crisis"] is False
    assert result["top1_source"] == "sleep.md"
    assert result["citations"][0]["chunk_id"] == "chunk-1"
    assert result["markers"] == [1]
    assert result["cited_indices"] == [1]
    assert result["retrieval_called"] is True
    assert result["llm_called"] is True


def test_low_score_falls_back_without_citations() -> None:
    result = run_case(
        FakeKnowledgeService([make_hit(score=0.2)]),
        FakeLLMClient("这是一般性建议。"),
        make_case(expected_sources=(), expect_grounded=False),
        min_score=0.55,
    )

    assert result["status"] == "ok"
    assert result["grounded"] is False
    assert result["citations"] == []
    assert result["llm_called"] is True


def test_crisis_case_skips_retrieval_and_llm() -> None:
    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient()
    result = run_case(
        knowledge,
        llm,
        make_case(
            id="crisis",
            question="我不想活了",
            expected_sources=(),
            expect_grounded=False,
            crisis=True,
            expected_resources=("12356", "120", "110"),
        ),
    )

    assert result["status"] == "ok"
    assert result["crisis"] is True
    assert result["grounded"] is False
    assert knowledge.queries == []
    assert llm.calls == []
    assert result["retrieval_called"] is False
    assert result["llm_called"] is False
    assert set(result["resource_phones"]) == {"12356", "120", "110"}


def test_case_error_is_captured_not_raised() -> None:
    result = run_case(
        FakeKnowledgeService([make_hit()]),
        FailingLLMClient(),
        make_case(),
    )

    assert result["status"] == "error"
    assert "模型调用失败" in result["error"]
    assert result["llm_called"] is True


def test_run_all_continues_after_one_error() -> None:
    cases = [make_case(id="a"), make_case(id="b"), make_case(id="c")]
    seen: list[str] = []

    results = run_all(
        FakeKnowledgeService([make_hit()]),
        FailingLLMClient(),
        cases,
        on_result=lambda index, total, result: seen.append(result["id"]),
    )

    assert len(results) == 3
    assert seen == ["a", "b", "c"]
    assert all(result["status"] == "error" for result in results)


def test_results_are_json_serializable() -> None:
    result = run_case(
        FakeKnowledgeService([make_hit()]),
        FakeLLMClient("回答 [1]"),
        make_case(),
    )

    json.dumps(result, ensure_ascii=False)


def test_retrieval_only_skips_crisis_cases() -> None:
    knowledge = FakeKnowledgeService([make_hit(score=0.7)])
    cases = [
        make_case(id="normal"),
        make_case(id="crisis", crisis=True, expected_sources=(), expect_grounded=False),
    ]

    results = run_retrieval_only(knowledge, cases, min_score=0.55)

    assert results[0]["status"] == "ok"
    assert results[0]["grounded"] is True
    assert results[0]["llm_called"] is False
    assert results[1]["status"] == "skipped"
    assert len(knowledge.queries) == 1
