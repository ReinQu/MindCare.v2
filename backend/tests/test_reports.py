from app.reports import BAND_GUIDANCE, build_report
from app.scales import GAD7, PHQ9, SCALES, score_answers


def make_answers(scale, scores: list[int]) -> dict[str, int]:
    return {question.id: score for question, score in zip(scale.questions, scores)}


def report_for(scale, scores: list[int]):
    result = score_answers(scale, make_answers(scale, scores))
    report = build_report(
        scale,
        total_score=result.total_score,
        max_score=result.max_score,
        band_label=result.band.label,
        crisis_flag=result.crisis_flag,
    )
    return result, report


def test_every_scale_band_has_guidance() -> None:
    for scale in SCALES.values():
        assert scale.id in BAND_GUIDANCE
        for band in scale.bands:
            assert band.label in BAND_GUIDANCE[scale.id]


def test_report_contains_headline_and_disclaimer() -> None:
    result, report = report_for(PHQ9, [0] * 9)

    assert "PHQ-9" in report.headline
    assert "无/最低" in report.headline
    assert "0/27" in report.headline
    assert report.interpretation
    assert report.suggestions
    assert report.crisis_alert is None
    assert report.resources == []
    assert report.disclaimer


def test_crisis_alert_appears_even_when_total_score_is_low() -> None:
    result, report = report_for(PHQ9, [0] * 8 + [1])

    assert result.total_score == 1
    assert "需要立即关注" in report.headline
    assert "优先关注" in report.interpretation
    assert report.crisis_alert is not None
    assert {item.phone for item in report.resources} == {"12356", "120"}
    assert any("不要独自" in item or "陪" in item for item in report.suggestions)


def test_gad7_never_gets_crisis_alert() -> None:
    result, report = report_for(GAD7, [3] * 7)

    assert result.total_score == 21
    assert report.crisis_alert is None
    assert report.resources == []
