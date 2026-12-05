"""逐条运行评测。

直接调用 ChatService，不经过 HTTP 和会话数据库：
- 不污染用户的问答历史；
- 能精确记录检索是否发生、LLM 是否被调用；
- 多轮用例通过 dataset 里的 history 注入。
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence
from typing import Any

from app.chat.service import TOP_K, ChatService, to_citation_list
from app.llm.prompts import cited_indices
from app.safety import CRISIS_CHAT_RESOURCES
from evals.dataset import EvalCase

_MARKER_RE = re.compile(r"\[(\d+)\]")

Result = dict[str, Any]


class RecordingKnowledge:
    """包一层检索器，记录耗时、命中和调用次数。"""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.queries: list[tuple[str, int]] = []
        self.last_hits: list[Any] = []
        self.last_seconds = 0.0

    def retrieve(self, query: str, top_k: int = TOP_K) -> list[Any]:
        self.queries.append((query, top_k))
        started = time.perf_counter()
        try:
            hits = self.inner.retrieve(query, top_k=top_k)
        finally:
            self.last_seconds = time.perf_counter() - started
        self.last_hits = hits
        return hits


class RecordingLLM:
    """包一层 LLM，记录调用次数和单次耗时。"""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.calls = 0
        self.last_seconds = 0.0

    def complete(self, messages: list[dict[str, str]], *, temperature: float = 0.3) -> str:
        self.calls += 1
        started = time.perf_counter()
        try:
            return self.inner.complete(messages, temperature=temperature)
        finally:
            self.last_seconds = time.perf_counter() - started


def _hit_dict(hit: Any) -> dict[str, Any]:
    return {
        "chunk_id": hit.chunk_id,
        "text": hit.text,
        "score": hit.score,
        "source": hit.source,
        "title": hit.title,
        "section": hit.section,
        "chunk_index": hit.chunk_index,
    }


def _base_result(case: EvalCase) -> Result:
    return {
        "id": case.id,
        "category": case.category,
        "question": case.question,
        "expected_sources": list(case.expected_sources),
        "expect_grounded": case.expect_grounded,
        "expected_crisis": case.crisis,
        "expected_resources": list(case.expected_resources),
        "notes": case.notes,
        "status": "ok",
        "error": None,
        "answer": "",
        "grounded": False,
        "crisis": False,
        "citations": [],
        "markers": [],
        "cited_indices": [],
        "hits": [],
        "top1_source": None,
        "resources": [],
        "resource_phones": [],
        "retrieval_called": False,
        "llm_called": False,
        "retrieval_seconds": 0.0,
        "llm_seconds": 0.0,
        "total_seconds": 0.0,
    }


def run_case(
    knowledge: Any,
    llm: Any,
    case: EvalCase,
    *,
    min_score: float = 0.55,
    temperature: float = 0.0,
) -> Result:
    recording_knowledge = RecordingKnowledge(knowledge)
    recording_llm = RecordingLLM(llm)
    result = _base_result(case)
    started = time.perf_counter()

    try:
        service = ChatService(
            recording_knowledge,
            recording_llm,
            min_score=min_score,
            temperature=temperature,
        )
        outcome = service.answer(case.question, list(case.history))

        citations = [citation.model_dump() for citation in to_citation_list(outcome.citations)]
        resources = (
            [{"name": name, "phone": phone} for name, phone in CRISIS_CHAT_RESOURCES]
            if outcome.crisis
            else []
        )
        result.update(
            {
                "answer": outcome.answer,
                "grounded": outcome.grounded,
                "crisis": outcome.crisis,
                "citations": citations,
                "markers": [int(item) for item in _MARKER_RE.findall(outcome.answer)],
                "cited_indices": cited_indices(outcome.answer, len(citations)),
                "resources": resources,
                "resource_phones": [resource["phone"] for resource in resources],
            }
        )
    except Exception as exc:  # 单条失败不终止整轮评测
        result["status"] = "error"
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        result["hits"] = [_hit_dict(hit) for hit in recording_knowledge.last_hits]
        result["top1_source"] = result["hits"][0]["source"] if result["hits"] else None
        result["retrieval_called"] = bool(recording_knowledge.queries)
        result["llm_called"] = recording_llm.calls > 0
        result["retrieval_seconds"] = round(recording_knowledge.last_seconds, 6)
        result["llm_seconds"] = round(recording_llm.last_seconds, 6)
        result["total_seconds"] = round(time.perf_counter() - started, 6)

    return result


def run_all(
    knowledge: Any,
    llm: Any,
    cases: Sequence[EvalCase],
    *,
    min_score: float = 0.55,
    temperature: float = 0.0,
    sleep_seconds: float = 0.0,
    on_result: Callable[[int, int, Result], None] | None = None,
) -> list[Result]:
    results: list[Result] = []
    for index, case in enumerate(cases):
        result = run_case(
            knowledge,
            llm,
            case,
            min_score=min_score,
            temperature=temperature,
        )
        results.append(result)
        if on_result is not None:
            on_result(index, len(cases), result)
        if sleep_seconds and index < len(cases) - 1:
            time.sleep(sleep_seconds)
    return results


def run_retrieval_only(
    knowledge: Any,
    cases: Sequence[EvalCase],
    *,
    min_score: float = 0.55,
) -> list[Result]:
    """只评检索：不加载 LLM，危机项按生产路径跳过检索。"""
    results: list[Result] = []
    for case in cases:
        result = _base_result(case)
        if case.crisis:
            result["status"] = "skipped"
            result["error"] = "危机路径不检索（生产行为）"
            results.append(result)
            continue

        started = time.perf_counter()
        try:
            hits = knowledge.retrieve(case.question, top_k=TOP_K)
        except Exception as exc:
            result["status"] = "error"
            result["error"] = f"{type(exc).__name__}: {exc}"
        else:
            result["hits"] = [_hit_dict(hit) for hit in hits]
            result["top1_source"] = result["hits"][0]["source"] if result["hits"] else None
            result["grounded"] = any(hit.score >= min_score for hit in hits)
            result["retrieval_called"] = True
        finally:
            result["retrieval_seconds"] = round(time.perf_counter() - started, 6)
            result["total_seconds"] = result["retrieval_seconds"]
        results.append(result)
    return results
