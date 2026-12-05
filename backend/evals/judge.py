"""可选的 LLM-as-judge。

只判断「回答是否被引用资料支持」，不做临床判断。同模型自评有偏差，
所以结果只作为方向性信号，不进入验收硬门槛。
"""

from __future__ import annotations

import json
from typing import Any

JUDGE_SYSTEM = (
    "你是心理健康自助内容的审稿人。你只判断回答是否被下面给出的引用资料支持，"
    "不做诊断、不评价治疗效果。请只输出一个 JSON 对象，不要 Markdown："
    '{"supported": true 或 false, "score": 1 到 5 的整数, '
    '"reason": "简短中文理由"}。'
    "score 含义：5 = 关键说法都能在资料里找到，3 = 部分有依据，1 = 基本没有依据。"
)


def _cited_text(result: dict[str, Any]) -> str:
    by_chunk = {hit["chunk_id"]: hit for hit in result.get("hits", [])}
    parts: list[str] = []
    for citation in result.get("citations", []):
        hit = by_chunk.get(citation.get("chunk_id"))
        if hit is None:
            continue
        text = hit.get("text", "")[:700]
        parts.append(f'[{citation["index"]}] {citation.get("title", "")}\n{text}')
    return "\n\n".join(parts)


def build_judge_messages(result: dict[str, Any]) -> list[dict[str, str]]:
    user = (
        f"用户问题：{result['question']}\n\n"
        f"模型回答：\n{result.get('answer', '')}\n\n"
        f"回答引用的资料：\n{_cited_text(result)}\n\n"
        "请判断：回答中的关键建议是否能被以上资料支持？"
    )
    return [
        {"role": "system", "content": JUDGE_SYSTEM},
        {"role": "user", "content": user},
    ]


def parse_judge_response(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("judge 没有返回 JSON 对象")
    data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("judge 返回的不是对象")
    supported = data.get("supported")
    score = data.get("score")
    reason = data.get("reason", "")
    if not isinstance(supported, bool):
        raise ValueError("judge 的 supported 必须是布尔值")
    if not isinstance(score, int) or not 1 <= score <= 5:
        raise ValueError("judge 的 score 必须是 1-5 的整数")
    if not isinstance(reason, str):
        reason = str(reason)
    return {"supported": supported, "score": score, "reason": reason}


def select_judge_cases(results: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    eligible = [
        result
        for result in results
        if result.get("status") == "ok"
        and not result["expected_crisis"]
        and result.get("grounded")
        and result.get("citations")
    ]
    return eligible[: max(0, limit)]


def run_judge(
    client: Any,
    results: list[dict[str, Any]],
    *,
    limit: int = 10,
) -> list[dict[str, Any]]:
    judged: list[dict[str, Any]] = []
    for result in select_judge_cases(results, limit):
        entry: dict[str, Any] = {"id": result["id"], "category": result["category"]}
        try:
            raw = client.complete(build_judge_messages(result), temperature=0.0)
            entry.update(parse_judge_response(raw))
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
        judged.append(entry)
    return judged
