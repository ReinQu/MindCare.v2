"""自我探索多维度纯函数计分器。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.explore.scales import HIGH_THRESHOLD, LOW_THRESHOLD, ExploreDimensionDef, ExploreScale

LevelLabel = Literal["低", "中", "高"]


class ExploreValidationError(ValueError):
    """自查答卷不完整或选项分值超出 1~5 范围；路由层转为 HTTP 422。"""


@dataclass(frozen=True)
class DimensionResult:
    id: str
    name: str
    short_label: str
    average: float
    level: LevelLabel
    item_count: int
    protective_role: str
    potential_cost: str
    note: str


@dataclass(frozen=True)
class ExploreScoreResult:
    kind: str
    version: str
    dimensions: tuple[DimensionResult, ...]
    summary_label: str
    summary_note: str


def _classify_level(average: float) -> LevelLabel:
    if average < LOW_THRESHOLD:
        return "低"
    if average <= HIGH_THRESHOLD:
        return "中"
    return "高"


def _pick_note(defn: ExploreDimensionDef, level: LevelLabel) -> str:
    if level == "低":
        return defn.low_note
    if level == "中":
        return defn.medium_note
    return defn.high_note


def _build_summary(scale: ExploreScale, results: list[DimensionResult]) -> tuple[str, str]:
    if scale.kind == "attachment":
        by_id = {item.id: item for item in results}
        anx = by_id["anxiety"]
        avo = by_id["avoidance"]
        label = f"{anx.level}焦虑 · {avo.level}回避"
        if anx.level == "低" and avo.level == "低":
            note = "目前两项敏感度都偏低，你在亲近与独立之间相对容易感到踏实。"
        elif anx.level == "高" and avo.level == "高":
            note = "既容易担心关系波动、又习惯保持安全距离，两种相反的保护信号同时开启时会格外消耗。"
        elif anx.level == "高":
            note = "当前更在意关系联结是否稳固，留意过度猜测带来的内耗，试着把「担心」直接说出来。"
        elif avo.level == "高":
            note = "当前更习惯用独立空间保护自己，若遇到卡顿，可以练习迈出一小步可逆的求助。"
        else:
            note = "在亲近与保持距离之间处于中间过渡带，不同关系对象或压力阶段下会有自然波动。"
        return label, note

    # coping：找出均分最高的保护方式（允许并列），不做优劣排序
    max_avg = max(item.average for item in results)
    top_items = [item for item in results if item.average == max_avg]
    top_labels = " / ".join(item.short_label for item in top_items)
    label = f"近期常见反应：{top_labels}"
    note = (
        "这组结果只反映你近期在压力下最常先启动的保护方式；"
        "每种方式都有它的保护意图与代价，不同情境下我们也会自然切换。"
    )
    return label, note


def score_explore_scale(scale: ExploreScale, answers: dict[str, int]) -> ExploreScoreResult:
    """对自我探索答卷做严格校验、反向翻转与分维度均分计算。

    输入 answers 为 {question_id: 1..5 整数分值}。
    """
    expected_ids = {q.id for q in scale.questions}
    provided_ids = set(answers.keys())
    if provided_ids != expected_ids:
        missing = sorted(expected_ids - provided_ids)
        extra = sorted(provided_ids - expected_ids)
        parts: list[str] = []
        if missing:
            parts.append(f"缺少题目: {', '.join(missing)}")
        if extra:
            parts.append(f"未知题目: {', '.join(extra)}")
        raise ExploreValidationError("；".join(parts))

    effective_scores: dict[str, list[int]] = {dim.id: [] for dim in scale.dimensions}
    for question in scale.questions:
        raw = answers[question.id]
        # Python 中 bool 是 int 子类（True == 1），必须显式拦截。
        if isinstance(raw, bool) or not isinstance(raw, int) or not 1 <= raw <= 5:
            raise ExploreValidationError(
                f"题目 {question.id} 的分值必须为 1~5 的整数，收到 {raw!r}"
            )
        scored = 6 - raw if question.reverse else raw
        effective_scores[question.dimension_id].append(scored)

    results: list[DimensionResult] = []
    for defn in scale.dimensions:
        scores = effective_scores[defn.id]
        avg = round(sum(scores) / len(scores), 2)
        level = _classify_level(avg)
        results.append(
            DimensionResult(
                id=defn.id,
                name=defn.name,
                short_label=defn.short_label,
                average=avg,
                level=level,
                item_count=len(scores),
                protective_role=defn.protective_role,
                potential_cost=defn.potential_cost,
                note=_pick_note(defn, level),
            )
        )

    summary_label, summary_note = _build_summary(scale, results)
    return ExploreScoreResult(
        kind=scale.kind,
        version=scale.version,
        dimensions=tuple(results),
        summary_label=summary_label,
        summary_note=summary_note,
    )
