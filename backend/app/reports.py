from app.safety import (
    CRISIS_ALERT_MESSAGE,
    CRISIS_RESOURCES,
    CRISIS_SUGGESTIONS,
    DISCLAIMER,
)
from app.scales import Scale
from app.schemas import CrisisResourceOut, ReportOut

TEMPLATE_VERSION = "1.0"

BAND_GUIDANCE: dict[str, dict[str, tuple[str, tuple[str, ...]]]] = {
    "phq9": {
        "无/最低": (
            "本次筛查未提示明显的抑郁症状。",
            (
                "继续保持规律作息、适度运动和与亲友的联系。",
                "如果你仍然感到困扰，可以在两周后复测或咨询专业人员。",
            ),
        ),
        "轻度": (
            "本次筛查提示可能存在轻度抑郁症状。",
            (
                "可以先尝试自助练习、规律作息和适度运动。",
                "建议在 2~4 周后复测；如果症状持续或加重，请咨询心理咨询师或医生。",
            ),
        ),
        "中度": (
            "本次筛查提示可能存在中度抑郁症状。",
            (
                "建议尽快预约心理咨询师或精神科/心理科医生做进一步评估。",
                "在等待评估期间，尽量保持日常作息，并让可信任的人知道你的情况。",
            ),
        ),
        "中重度": (
            "本次筛查提示可能存在中重度抑郁症状。",
            (
                "建议尽快到精神科或心理科就诊，接受专业评估。",
                "如果症状明显影响工作、学习或生活，请不要独自硬撑，尽快联系专业人员。",
            ),
        ),
        "重度": (
            "本次筛查提示可能存在重度抑郁症状。",
            (
                "建议尽快就医，由专业人员评估并制定支持方案。",
                "如果出现伤害自己的念头或无法照顾自己，请立即联系急救或心理援助热线。",
            ),
        ),
    },
    "gad7": {
        "无/最低": (
            "本次筛查未提示明显的焦虑症状。",
            (
                "继续保持规律作息、适度运动和与亲友的联系。",
                "如果紧张或担忧仍然影响生活，可以在两周后复测或咨询专业人员。",
            ),
        ),
        "轻度": (
            "本次筛查提示可能存在轻度焦虑症状。",
            (
                "可以尝试规律作息、适度运动、减少咖啡因，并练习缓慢呼吸。",
                "建议在 2~4 周后复测；如果症状持续或加重，请咨询专业人员。",
            ),
        ),
        "中度": (
            "本次筛查提示可能存在中度焦虑症状。",
            (
                "建议预约心理咨询师或精神科/心理科医生做进一步评估。",
                "在等待评估期间，尽量保持日常作息，并让可信任的人知道你的情况。",
            ),
        ),
        "重度": (
            "本次筛查提示可能存在重度焦虑症状。",
            (
                "建议尽快就医，由专业人员评估并制定支持方案。",
                "如果焦虑明显影响日常生活，请不要独自硬撑，尽快联系专业人员。",
            ),
        ),
    },
}

FALLBACK_GUIDANCE = (
    "本次筛查结果仅供自助参考。",
    ("如需进一步了解，请咨询专业人员。",),
)


def build_report(
    scale: Scale,
    *,
    total_score: int,
    max_score: int,
    band_label: str,
    crisis_flag: bool,
) -> ReportOut:
    interpretation, suggestions = BAND_GUIDANCE.get(scale.id, {}).get(
        band_label, FALLBACK_GUIDANCE
    )

    if crisis_flag:
        # 总分处于低区间不代表安全：自伤念头题的得分优先级高于总分分级。
        headline = f"{scale.name} 筛查结果：需要立即关注（{total_score}/{max_score} 分）"
        interpretation = (
            f"本次总分处于「{band_label}」区间，但你在涉及自我伤害的题目上给出了非零回答，"
            "这比总分更值得优先关注。"
        )
        suggestions = (*CRISIS_SUGGESTIONS, *suggestions)
    else:
        headline = f"{scale.name} 筛查结果：{band_label}（{total_score}/{max_score} 分）"

    return ReportOut(
        template_version=TEMPLATE_VERSION,
        headline=headline,
        interpretation=interpretation,
        suggestions=list(suggestions),
        crisis_alert=CRISIS_ALERT_MESSAGE if crisis_flag else None,
        resources=(
            [CrisisResourceOut(name=name, phone=phone) for name, phone in CRISIS_RESOURCES]
            if crisis_flag
            else []
        ),
        disclaimer=DISCLAIMER,
    )
