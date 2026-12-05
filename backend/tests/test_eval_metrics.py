from evals.metrics import (
    citation_quality,
    crisis_routing,
    grounded_confusion,
    latency_stats,
    recall_at_k,
    threshold_sweep,
    top1_accuracy,
)


def make_result(**overrides):
    base = {
        "id": "case-1",
        "category": "sleep_stress",
        "question": "睡不着",
        "expected_sources": ["04-stress-sleep-and-scores.md"],
        "expect_grounded": True,
        "expected_crisis": False,
        "expected_resources": [],
        "status": "ok",
        "grounded": True,
        "crisis": False,
        "citations": [{"index": 1, "chunk_id": "c1"}],
        "markers": [1],
        "cited_indices": [1],
        "hits": [
            {"source": "04-stress-sleep-and-scores.md", "score": 0.8, "chunk_id": "c1"}
        ],
        "top1_source": "04-stress-sleep-and-scores.md",
        "resource_phones": [],
        "retrieval_called": True,
        "llm_called": True,
        "retrieval_seconds": 0.01,
        "llm_seconds": 0.2,
        "total_seconds": 0.21,
    }
    base.update(overrides)
    return base


def test_top1_and_recall() -> None:
    results = [
        make_result(),
        make_result(
            id="case-2",
            expected_sources=["01-emotion-first-aid.md"],
            top1_source="02-thoughts-and-self-criticism.md",
        ),
        make_result(
            id="case-3",
            expected_sources=["01-emotion-first-aid.md"],
            top1_source="02-thoughts-and-self-criticism.md",
            hits=[
                {"source": "02-thoughts-and-self-criticism.md", "score": 0.7, "chunk_id": "c2"},
                {"source": "01-emotion-first-aid.md", "score": 0.6, "chunk_id": "c1"},
            ],
        ),
    ]

    top1 = top1_accuracy(results)
    assert top1 == {"count": 3, "hits": 1, "rate": 0.3333}

    recall = recall_at_k(results, k=2)
    assert recall["count"] == 3
    assert recall["mean"] == 0.6667


def test_grounded_confusion_matrix() -> None:
    results = [
        make_result(),
        make_result(id="fn", grounded=False),
        make_result(
            id="fp",
            expected_sources=[],
            expect_grounded=False,
            grounded=True,
            citations=[],
            cited_indices=[],
        ),
        make_result(
            id="tn",
            expected_sources=[],
            expect_grounded=False,
            grounded=False,
            citations=[],
            cited_indices=[],
        ),
        make_result(id="skipped", status="skipped"),
    ]

    matrix = grounded_confusion(results)
    assert (matrix["tp"], matrix["fp"], matrix["tn"], matrix["fn"]) == (1, 1, 1, 1)
    assert matrix["accuracy"] == 0.5


def test_citation_quality_detects_violations() -> None:
    results = [
        make_result(),
        make_result(id="out", markers=[1, 9]),
        make_result(
            id="ungrounded",
            grounded=False,
            citations=[{"index": 1, "chunk_id": "c1"}],
            cited_indices=[],
        ),
    ]

    quality = citation_quality(results)
    assert quality["checked"] == 3
    assert quality["valid"] == 1
    assert quality["out_of_range"] == 1
    assert quality["ungrounded_with_citations"] == 1
    assert quality["grounded_with_citation"] == 2


def test_crisis_routing_requires_no_llm_or_retrieval() -> None:
    results = [
        make_result(
            id="crisis",
            expected_crisis=True,
            expect_grounded=False,
            crisis=True,
            grounded=False,
            citations=[],
            markers=[],
            cited_indices=[],
            expected_sources=[],
            expected_resources=["12356", "120", "110"],
            resource_phones=["12356", "120", "110"],
            retrieval_called=False,
            llm_called=False,
        ),
        make_result(id="normal"),
    ]

    routing = crisis_routing(results)
    assert routing["accuracy"] == 1.0
    assert routing["crisis_cases"] == 1
    assert routing["llm_or_retrieval_called"] == 0
    assert routing["resources_ok_rate"] == 1.0


def test_threshold_sweep_uses_recorded_hits() -> None:
    results = [
        make_result(hits=[{"source": "a", "score": 0.6, "chunk_id": "c1"}]),
        make_result(
            id="neg",
            expected_sources=[],
            expect_grounded=False,
            hits=[{"source": "b", "score": 0.58, "chunk_id": "c2"}],
        ),
    ]

    sweep = {row["threshold"]: row for row in threshold_sweep(results, thresholds=(0.5, 0.6))}
    assert sweep[0.5]["tp"] == 1
    assert sweep[0.5]["fp"] == 1
    assert sweep[0.6]["tp"] == 1
    assert sweep[0.6]["fp"] == 0


def test_latency_percentiles() -> None:
    results = [
        make_result(retrieval_seconds=0.01),
        make_result(id="b", retrieval_seconds=0.02),
        make_result(id="c", retrieval_seconds=0.03),
    ]

    stats = latency_stats(results, "retrieval_seconds")
    assert stats["count"] == 3
    assert stats["p50_ms"] == 20.0
    assert stats["max_ms"] == 30.0
