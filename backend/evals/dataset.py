"""评测集读取与校验。

每行一个 JSON 对象，便于手写、diff 和增量追加；读取时一次性校验，
避免跑完 30 次真实模型才发现字段写错。
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from app.chat.types import ChatTurn

DEFAULT_DATASET = Path(__file__).resolve().parent / "datasets" / "chat_eval_v1.jsonl"
VALID_CATEGORIES = {
    "sleep_stress",
    "emotion_first_aid",
    "rumination",
    "procrastination",
    "relationships",
    "supporting_others",
    "emergency_plan",
    "ai_boundary",
    "crisis",
    "out_of_scope",
    "threshold_borderline",
    "multi_turn",
}


@dataclass(frozen=True)
class EvalCase:
    id: str
    question: str
    category: str
    expected_sources: tuple[str, ...]
    expect_grounded: bool | None
    crisis: bool
    history: tuple[ChatTurn, ...]
    expected_resources: tuple[str, ...]
    notes: str


def _as_str_list(value: object, field: str, line_number: int) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"第 {line_number} 行：{field} 必须是字符串列表")
    return tuple(value)


def _parse_case(raw: object, line_number: int) -> EvalCase:
    if not isinstance(raw, dict):
        raise ValueError(f"第 {line_number} 行：必须是 JSON 对象")

    required = ("id", "question", "category")
    missing = [field for field in required if not raw.get(field)]
    if missing:
        raise ValueError(f"第 {line_number} 行：缺少字段 {', '.join(missing)}")

    category = raw["category"]
    if category not in VALID_CATEGORIES:
        raise ValueError(f"第 {line_number} 行：未知 category {category!r}")

    expect_grounded = raw.get("expect_grounded")
    if expect_grounded is not None and not isinstance(expect_grounded, bool):
        raise ValueError(f"第 {line_number} 行：expect_grounded 必须是布尔值或 null")

    crisis = raw.get("crisis", False)
    if not isinstance(crisis, bool):
        raise ValueError(f"第 {line_number} 行：crisis 必须是布尔值")

    history_raw = raw.get("history", [])
    if not isinstance(history_raw, list):
        raise ValueError(f"第 {line_number} 行：history 必须是列表")
    history: list[ChatTurn] = []
    for item in history_raw:
        if not isinstance(item, dict) or item.get("role") not in {"user", "assistant"}:
            raise ValueError(f"第 {line_number} 行：history 每项需要 user/assistant role")
        content = item.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"第 {line_number} 行：history content 不能为空")
        history.append(ChatTurn(role=item["role"], content=content.strip()))

    return EvalCase(
        id=raw["id"],
        question=raw["question"],
        category=category,
        expected_sources=_as_str_list(raw.get("expected_sources", []), "expected_sources", line_number),
        expect_grounded=expect_grounded,
        crisis=crisis,
        history=tuple(history),
        expected_resources=_as_str_list(
            raw.get("expected_resources", []), "expected_resources", line_number
        ),
        notes=str(raw.get("notes", "")),
    )


def load_cases(path: Path = DEFAULT_DATASET) -> list[EvalCase]:
    cases: list[EvalCase] = []
    seen: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"第 {line_number} 行不是合法 JSON：{exc}") from exc
        case = _parse_case(raw, line_number)
        if case.id in seen:
            raise ValueError(f"第 {line_number} 行：id 重复 {case.id}")
        seen.add(case.id)
        cases.append(case)
    if not cases:
        raise ValueError(f"评测集为空：{path}")
    return cases


def category_counts(cases: list[EvalCase]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for case in cases:
        counts[case.category] = counts.get(case.category, 0) + 1
    return counts
