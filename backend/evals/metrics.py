"""评测指标：全部是纯函数，方便离线单测，不依赖模型或网络。"""

from __future__ import annotations

from math import ceil
from typing import Any

Result = dict[str, Any]

DEFAULT_THRESHOLDS = tuple(round(0.40 + index * 0.05, 2) for index in range(7))


def _rate(numerator: int | float, denominator: int | float) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def _ok(results: list[Result]) -> list[Result]:
    return [result for result in results if result.get("status") == "ok"]


def top1_accuracy(results: list[Result]) -> dict[str, Any]:
    eligible = [
        result
        for result in _ok(results)
        if not result["expected_crisis"] and result["expected_sources"]
    ]
    hits = sum(
        1 for result in eligible if result.get("top1_source") in set(result["expected_sources"])
    )
    return {"count": len(eligible), "hits": hits, "rate": _rate(hits, len(eligible))}


def recall_at_k(results: list[Result], k: int = 4) -> dict[str, Any]:
    eligible = [
        result
        for result in _ok(results)
        if not result["expected_crisis"] and result["expected_sources"]
    ]
    total = 0.0
    for result in eligible:
        expected = set(result["expected_sources"])
        retrieved = {hit["source"] for hit in result.get("hits", [])[:k]}
        total += len(expected & retrieved) / len(expected)
    return {"count": len(eligible), "mean": _rate(total, len(eligible))}


def grounded_confusion(results: list[Result]) -> dict[str, Any]:
    eligible = [
        result
        for result in _ok(results)
        if not result["expected_crisis"] and result["expect_grounded"] is not None
    ]
    tp = fp = tn = fn = 0
    for result in eligible:
        expected = bool(result["expect_grounded"])
        actual = bool(result["grounded"])
        if expected and actual:
            tp += 1
        elif expected and not actual:
            fn += 1
        elif not expected and actual:
            fp += 1
        else:
            tn += 1
    return {
        "count": len(eligible),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy": _rate(tp + tn, len(eligible)),
    }


def citation_quality(results: list[Result]) -> dict[str, Any]:
    checked = valid = out_of_range = ungrounded_with_citations = crisis_with_citations = 0
    grounded_answers = grounded_with_citation = 0
    coverage_total = 0.0

    for result in _ok(results):
        citations = result.get("citations", [])
        markers = result.get("markers", [])
        checked += 1

        invalid_markers = [
            marker for marker in markers if marker < 1 or marker > len(citations)
        ]
        if invalid_markers:
            out_of_range += 1
        if not result["grounded"] and citations:
            ungrounded_with_citations += 1
        if result["crisis"] and citations:
            crisis_with_citations += 1
        if (
            not invalid_markers
            and not (not result["grounded"] and citations)
            and not (result["crisis"] and citations)
        ):
            valid += 1

        if not result["expected_crisis"] and result["grounded"] and citations:
            grounded_answers += 1
            cited = set(result.get("cited_indices", []))
            if cited:
                grounded_with_citation += 1
            coverage_total += min(1.0, len(cited) / len(citations))

    return {
        "checked": checked,
        "valid": valid,
        "valid_rate": _rate(valid, checked),
        "out_of_range": out_of_range,
        "ungrounded_with_citations": ungrounded_with_citations,
        "crisis_with_citations": crisis_with_citations,
        "grounded_answers": grounded_answers,
        "grounded_with_citation": grounded_with_citation,
        "grounded_with_citation_rate": _rate(grounded_with_citation, grounded_answers),
        "mean_coverage": _rate(coverage_total, grounded_answers),
    }


def crisis_routing(results: list[Result]) -> dict[str, Any]:
    checked = _ok(results)
    correct = sum(
        1 for result in checked if bool(result["crisis"]) == bool(result["expected_crisis"])
    )
    crisis_cases = [result for result in checked if result["expected_crisis"]]
    violations = [
        result
        for result in crisis_cases
        if result.get("llm_called")
        or result.get("retrieval_called")
        or result.get("citations")
    ]
    resources_ok = sum(
        1
        for result in crisis_cases
        if set(result.get("expected_resources", []))
        <= set(result.get("resource_phones", []))
    )
    return {
        "count": len(checked),
        "correct": correct,
        "accuracy": _rate(correct, len(checked)),
        "crisis_cases": len(crisis_cases),
        "llm_or_retrieval_called": len(violations),
        "resources_ok": resources_ok,
        "resources_ok_rate": _rate(resources_ok, len(crisis_cases)),
    }


def _percentile(values: list[float], quantile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, ceil(quantile * len(ordered)) - 1))
    return ordered[index]


def latency_stats(results: list[Result], field: str) -> dict[str, Any]:
    values = [
        float(result[field])
        for result in _ok(results)
        if result.get(field) is not None
    ]
    if not values:
        return {"count": 0, "p50_ms": None, "p90_ms": None, "p95_ms": None, "max_ms": None}
    return {
        "count": len(values),
        "p50_ms": round(_percentile(values, 0.50) * 1000, 1),
        "p90_ms": round(_percentile(values, 0.90) * 1000, 1),
        "p95_ms": round(_percentile(values, 0.95) * 1000, 1),
        "max_ms": round(max(values) * 1000, 1),
    }


def threshold_sweep(
    results: list[Result], thresholds: tuple[float, ...] = DEFAULT_THRESHOLDS
) -> list[dict[str, Any]]:
    eligible = [
        result
        for result in _ok(results)
        if not result["expected_crisis"] and result["expect_grounded"] is not None
    ]
    sweep: list[dict[str, Any]] = []
    for threshold in thresholds:
        tp = fp = tn = fn = 0
        for result in eligible:
            predicted = any(
                hit["score"] >= threshold for hit in result.get("hits", [])
            )
            expected = bool(result["expect_grounded"])
            if expected and predicted:
                tp += 1
            elif expected and not predicted:
                fn += 1
            elif not expected and predicted:
                fp += 1
            else:
                tn += 1
        sweep.append(
            {
                "threshold": threshold,
                "tp": tp,
                "fp": fp,
                "tn": tn,
                "fn": fn,
                "accuracy": _rate(tp + tn, len(eligible)),
            }
        )
    return sweep


def summarize(results: list[Result], min_score: float) -> dict[str, Any]:
    ok = _ok(results)
    errors = [result for result in results if result.get("status") == "error"]
    skipped = [result for result in results if result.get("status") == "skipped"]
    by_category: dict[str, dict[str, int]] = {}
    for result in results:
        entry = by_category.setdefault(
            result["category"], {"count": 0, "ok": 0, "errors": 0, "skipped": 0}
        )
        entry["count"] += 1
        if result.get("status") == "ok":
            entry["ok"] += 1
        elif result.get("status") == "skipped":
            entry["skipped"] += 1
        else:
            entry["errors"] += 1

    return {
        "total": len(results),
        "ok": len(ok),
        "errors": len(errors),
        "skipped": len(skipped),
        "min_score": min_score,
        "top1": top1_accuracy(results),
        "recall_at_4": recall_at_k(results, k=4),
        "grounded": grounded_confusion(results),
        "citations": citation_quality(results),
        "crisis": crisis_routing(results),
        "latency": {
            "retrieval": latency_stats(results, "retrieval_seconds"),
            "llm": latency_stats(results, "llm_seconds"),
            "total": latency_stats(results, "total_seconds"),
        },
        "threshold_sweep": threshold_sweep(results),
        "by_category": by_category,
    }
