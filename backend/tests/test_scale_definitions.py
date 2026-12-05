from app.scales import SCALES


def test_bands_cover_full_score_range_without_gaps_or_overlaps() -> None:
    for scale in SCALES.values():
        covered: list[int] = []
        for band in scale.bands:
            covered.extend(range(band.min_score, band.max_score + 1))

        assert covered == list(range(scale.max_score + 1)), f"{scale.id} 的分级区间有缺口或重叠"


def test_every_question_has_at_least_two_options() -> None:
    for scale in SCALES.values():
        for question in scale.questions:
            assert len(question.options) >= 2, f"{scale.id}/{question.id} 选项不足"


def test_crisis_question_id_points_to_an_existing_question() -> None:
    for scale in SCALES.values():
        if scale.crisis_question_id is None:
            continue
        question_ids = {question.id for question in scale.questions}
        assert scale.crisis_question_id in question_ids
