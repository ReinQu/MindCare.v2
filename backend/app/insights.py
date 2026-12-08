"""M10：量表测评趋势聚合（不补零、如实保留时间序列与分级参考线）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Assessment
from app.scales import Scale, get_scale

TrendDirection = Literal["improved", "stable", "worsened", "insufficient"]
TrendAnalysisLevel = Literal["calm", "watch", "priority"]


@dataclass(frozen=True)
class TrendPoint:
    id: int
    created_at: datetime
    total_score: int
    max_score: int
    band_label: str
    crisis_flag: bool


@dataclass(frozen=True)
class TrendReferenceLine:
    score: int
    label: str


@dataclass(frozen=True)
class TrendSummary:
    count: int
    latest_score: int | None
    previous_score: int | None
    delta: int | None
    direction: TrendDirection


@dataclass(frozen=True)
class TrendAnalysis:
    level: TrendAnalysisLevel
    headline: str
    overview: str
    suggestions: tuple[str, ...]
    crisis_reminder: str | None


@dataclass(frozen=True)
class TrendData:
    scale_id: str
    scale_name: str
    max_score: int
    points: tuple[TrendPoint, ...]
    reference_lines: tuple[TrendReferenceLine, ...]
    summary: TrendSummary
    analysis: TrendAnalysis | None = None


def _scale_specific_suggestions(scale_id: str, *, moderate_or_higher: bool) -> list[str]:
    if scale_id == "gad7":
        items = [
            "每天抽 2–3 分钟做慢呼气放松（呼气略长于吸气），先帮紧绷的身体降速。",
            "把反复打转的担心写到纸上，分成“今天能做的一小步”和“暂时无法控制的事”。",
        ]
    else:
        items = [
            "优先稳住入睡与起床节律，先把最基础的睡眠和进食照顾好。",
            "把待办拆成 5 分钟就能开始的最小动作，完成后允许自己休息，不苛求一次做完。",
        ]
    if moderate_or_higher:
        items.append("如果这类负荷已持续两周以上或影响学习与生活，建议预约学校心理中心或专业心理咨询。")
    else:
        items.append("和身边 1 位信任的朋友或家人简短聊聊近况，并在 1–2 周后复测观察走势。")
    return items


def analyze_trend(
    scale_id: str,
    scale_name: str,
    max_score: int,
    points: tuple[TrendPoint, ...],
    summary: TrendSummary,
) -> TrendAnalysis | None:
    """根据历次测评走势生成确定性规则解读与自助建议（非诊断、危机优先）。"""
    if len(points) < 2 or summary.latest_score is None or summary.delta is None:
        return None

    latest = points[-1]
    delta = summary.delta
    scores = [p.total_score for p in points]
    min_s, max_s = min(scores), max(scores)
    any_past_crisis = any(p.crisis_flag for p in points[:-1])

    if delta < 0:
        change_desc = f"较上次减少 {abs(delta)} 分"
    elif delta > 0:
        change_desc = f"较上次增加 {delta} 分"
    else:
        change_desc = "与上次持平"

    fact_sentence = (
        f"最近一次 {scale_name} 为 {latest.total_score}/{max_score} 分（{latest.band_label}），"
        f"{change_desc}；近 {len(points)} 次分数区间为 {min_s}–{max_s} 分。"
    )

    past_crisis_note = (
        "历史记录中曾出现过危机提示；若后续情绪再度波动或感到难以独自承受，"
        "请随时联系全国心理援助热线 12356 或身边可信任的人。"
        if any_past_crisis
        else None
    )

    if latest.crisis_flag:
        return TrendAnalysis(
            level="priority",
            headline="最近一次测评含风险信号，请优先获取支持",
            overview=(
                f"{fact_sentence} 无论分数升降，出现风险提示时都应把人身与情绪安全放在第一位，"
                "不要独自硬扛。"
            ),
            suggestions=(
                "优先拨打全国心理援助热线 12356、急救 120 或报警 110，并联系身边信任的亲友陪伴。",
                "暂时停下高消耗的事务，尽量避免独处，先让自己处于安全、有人照应的环境。",
                "尽快预约学校心理咨询中心或医院精神心理科做面对面评估。",
            ),
            crisis_reminder=(
                "最近一次测评触发了危机提示。请优先联系 12356（全国心理援助热线）、"
                "120 或 110，并让可信任的人陪在身边。"
            ),
        )

    if latest.total_score >= 15 and delta > -5:
        return TrendAnalysis(
            level="priority",
            headline="近期情绪负荷持续偏高，建议寻求专业支持",
            overview=(
                f"{fact_sentence} 当前仍处于较高负荷区间且未明显回落，单靠自我调节往往会很吃力，"
                "引入专业支持会更稳妥。"
            ),
            suggestions=(
                "建议尽快联系学校心理咨询中心或专业心理门诊，带着历次记录做一次系统评估。",
                "给近期学业或生活做减法，先保住基本睡眠、进食与安全作息。",
                "把近况告诉至少 1 位信任的亲友，为自己留出随时可求助的通道。",
            ),
            crisis_reminder=past_crisis_note,
        )

    if latest.total_score >= 10 and delta <= -5:
        return TrendAnalysis(
            level="watch",
            headline="较上次明显回落，但整体负荷仍需继续照护",
            overview=(
                f"{fact_sentence} 分数明显下降说明近期的休息或调整正在起作用，"
                "但目前仍在中等负荷区间，建议继续温和巩固，别急着立刻满负荷运转。"
            ),
            suggestions=(
                "回想最近几天哪一件小事让你稍微舒服了一点，把它保留进接下来的日常。",
                "给作息和任务留出缓冲空间，避免状态刚缓和就重新透支精力。",
                "1–2 周后再复测一次，观察分数是否继续稳定回落；若再次抬头可考虑预约专业咨询。",
            ),
            crisis_reminder=past_crisis_note,
        )

    if latest.total_score < 5:
        if delta < 0:
            headline = (
                "较上次明显回落，当前已回到低负荷区间"
                if abs(delta) >= 5
                else "较上次有所缓解，当前处于低负荷区间"
            )
            overview = (
                f"{fact_sentence} 整体情绪负荷明显减轻，说明你近期的自我照顾或外部支持起到了积极作用。"
            )
            suggestions = (
                "花 1 分钟记下这段时间真正帮到你的做法（如作息、倾诉、运动或放下某件事），留作以后的恢复清单。",
                "保持现在的稳定节律，不必过度紧盯分数；单次小波动属于正常现象。",
                "后续如果遇到高压阶段，再回来复测对照即可。",
            )
        else:
            headline = "整体走势平稳，当前处于低负荷区间"
            overview = (
                f"{fact_sentence} 近几次波动不大，整体情绪承载力较为稳定。"
            )
            suggestions = (
                "继续保持当前适合自己的作息与放松习惯。",
                "平时可以把精力放在让你有掌控感的小事上，提前攒好情绪缓冲垫。",
                "可以每隔 2–4 周做一次轻量回顾，作为日常自我观察记录。",
            )
        return TrendAnalysis(
            level="calm",
            headline=headline,
            overview=overview,
            suggestions=suggestions,
            crisis_reminder=past_crisis_note,
        )

    moderate_or_higher = latest.total_score >= 10
    if delta > 0:
        headline = (
            "较上次明显上升，近期压力或消耗可能在增加"
            if delta >= 5
            else "较上次有所上升，建议放慢节奏留意近况"
        )
        overview = (
            f"{fact_sentence} 分数上行通常和近期熬夜、任务堆积或人际消耗有关，"
            "先温和看看最近发生了什么变化，不必自责。"
        )
    elif delta < 0:
        headline = "较上次小幅回落，仍处于轻中度负荷区间"
        overview = (
            f"{fact_sentence} 走势正在向缓和方向移动，继续保持温和调整，同时留意是否仍有持续压力源。"
        )
    else:
        headline = "与上次持平，处于持续的轻中度负荷"
        overview = (
            f"{fact_sentence} 虽然没有继续加重，但长期停留在这一区间也会慢慢消耗精力，"
            "值得换一个小方法来帮自己减压。"
        )

    return TrendAnalysis(
        level="watch",
        headline=headline,
        overview=overview,
        suggestions=tuple(
            _scale_specific_suggestions(scale_id, moderate_or_higher=moderate_or_higher)
        ),
        crisis_reminder=past_crisis_note,
    )


def _extract_reference_lines(scale: Scale) -> tuple[TrendReferenceLine, ...]:
    lines: list[TrendReferenceLine] = []
    for band in scale.bands:
        if band.min_score > 0:
            lines.append(TrendReferenceLine(score=band.min_score, label=band.label))
    return tuple(lines)


def build_trend(db: Session, scale_id: str, *, limit: int = 30) -> TrendData | None:
    scale = get_scale(scale_id)
    if scale is None:
        return None

    # 先按时间倒序取最近 limit 条，再翻转为升序用于折线图从左到右绘制。
    rows = list(
        db.scalars(
            select(Assessment)
            .where(Assessment.scale_id == scale.id)
            .order_by(Assessment.created_at.desc(), Assessment.id.desc())
            .limit(limit)
        ).all()
    )
    rows.reverse()

    points = tuple(
        TrendPoint(
            id=row.id,
            created_at=row.created_at,
            total_score=row.total_score,
            max_score=row.max_score,
            band_label=row.band_label,
            crisis_flag=row.crisis_flag,
        )
        for row in rows
    )

    count = len(points)
    if count == 0:
        summary = TrendSummary(
            count=0,
            latest_score=None,
            previous_score=None,
            delta=None,
            direction="insufficient",
        )
    elif count == 1:
        summary = TrendSummary(
            count=1,
            latest_score=points[0].total_score,
            previous_score=None,
            delta=None,
            direction="insufficient",
        )
    else:
        latest = points[-1].total_score
        prev = points[-2].total_score
        delta = latest - prev
        if delta < 0:
            direction: TrendDirection = "improved"
        elif delta > 0:
            direction = "worsened"
        else:
            direction = "stable"
        summary = TrendSummary(
            count=count,
            latest_score=latest,
            previous_score=prev,
            delta=delta,
            direction=direction,
        )

    analysis = analyze_trend(
        scale_id=scale.id,
        scale_name=scale.name,
        max_score=scale.max_score,
        points=points,
        summary=summary,
    )

    return TrendData(
        scale_id=scale.id,
        scale_name=scale.name,
        max_score=scale.max_score,
        points=points,
        reference_lines=_extract_reference_lines(scale),
        summary=summary,
        analysis=analysis,
    )
