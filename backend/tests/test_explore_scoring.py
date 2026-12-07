import pytest

from app.explore import (
    ExploreValidationError,
    get_explore_scale,
    list_explore_scales,
    score_explore_scale,
)

FORBIDDEN_LABELS = ("安全型", "焦虑型", "回避型", "恐惧型", "人格障碍", "确诊")


def test_scale_definitions_have_expected_counts_and_non_diagnostic_copy() -> None:
    scales = list_explore_scales()
    assert [s.kind for s in scales] == ["attachment", "coping"]

    att = get_explore_scale("attachment")
    cop = get_explore_scale("coping")
    assert att is not None and len(att.questions) == 12
    assert cop is not None and len(cop.questions) == 16

    for scale in scales:
        assert len(scale.options) == 5
        for dim in scale.dimensions:
            assert dim.protective_role and dim.potential_cost
            combined = f"{dim.name}{dim.low_note}{dim.medium_note}{dim.high_note}"
            for bad in FORBIDDEN_LABELS:
                assert bad not in combined


def test_attachment_reverse_scoring_and_thresholds() -> None:
    att = get_explore_scale("attachment")
    assert att is not None

    # 焦虑题全选 1（反向 a9 选 5 -> 翻转成 1）；回避题全选 5（反向 a6/a12 选 1 -> 翻转成 5）
    answers: dict[str, int] = {}
    for q in att.questions:
        if q.dimension_id == "anxiety":
            answers[q.id] = 5 if q.reverse else 1
        else:
            answers[q.id] = 1 if q.reverse else 5

    result = score_explore_scale(att, answers)
    by_id = {d.id: d for d in result.dimensions}

    assert by_id["anxiety"].average == 1.0
    assert by_id["anxiety"].level == "低"
    assert by_id["avoidance"].average == 5.0
    assert by_id["avoidance"].level == "高"
    assert result.summary_label == "低焦虑 · 高回避"
    for bad in FORBIDDEN_LABELS:
        assert bad not in result.summary_label
        assert bad not in result.summary_note


def test_attachment_boundary_values_2_5_and_3_5() -> None:
    att = get_explore_scale("attachment")
    assert att is not None

    # 构造焦虑 6 题之和 = 15 (均分 2.50 -> 中), 回避 6 题之和 = 21 (均分 3.50 -> 中)
    anx_qs = [q for q in att.questions if q.dimension_id == "anxiety"]
    avo_qs = [q for q in att.questions if q.dimension_id == "avoidance"]
    anx_targets = [2, 2, 2, 3, 3, 3]  # sum=15 -> 2.50
    avo_targets = [3, 3, 3, 4, 4, 4]  # sum=21 -> 3.50

    answers: dict[str, int] = {}
    for q, target in zip(anx_qs, anx_targets, strict=True):
        answers[q.id] = 6 - target if q.reverse else target
    for q, target in zip(avo_qs, avo_targets, strict=True):
        answers[q.id] = 6 - target if q.reverse else target

    res_mid = score_explore_scale(att, answers)
    assert res_mid.summary_label == "中焦虑 · 中回避"

    # 焦虑降低 1 分 -> 14/6 = 2.33 (<2.5 低); 回避升高 1 分 -> 22/6 = 3.67 (>3.5 高)
    q_anx0 = anx_qs[0]
    answers[q_anx0.id] = 6 - 1 if q_anx0.reverse else 1
    q_avo0 = avo_qs[0]
    answers[q_avo0.id] = 6 - 4 if q_avo0.reverse else 4

    res_edge = score_explore_scale(att, answers)
    by_id = {d.id: d for d in res_edge.dimensions}
    assert by_id["anxiety"].level == "低"
    assert by_id["avoidance"].level == "高"


def test_coping_scoring_identifies_top_protective_styles() -> None:
    cop = get_explore_scale("coping")
    assert cop is not None

    answers = {
        q.id: (5 if q.dimension_id == "intellectualize" else 2)
        for q in cop.questions
    }
    res = score_explore_scale(cop, answers)
    assert "理智化与转移" in res.summary_label
    assert len(res.dimensions) == 4


def test_validation_rejects_missing_extra_bool_and_out_of_range() -> None:
    att = get_explore_scale("attachment")
    assert att is not None
    valid = {q.id: 3 for q in att.questions}

    missing = dict(valid)
    missing.pop("a1")
    with pytest.raises(ExploreValidationError, match="缺少题目"):
        score_explore_scale(att, missing)

    extra = dict(valid)
    extra["a99"] = 3
    with pytest.raises(ExploreValidationError, match="未知题目"):
        score_explore_scale(att, extra)

    for bad_value in (0, 6, True, "3"):
        bad = dict(valid)
        bad["a1"] = bad_value  # type: ignore[assignment]
        with pytest.raises(ExploreValidationError):
            score_explore_scale(att, bad)
