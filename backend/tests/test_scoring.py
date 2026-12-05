import pytest

from app.scales import GAD7, PHQ9, AnswerValidationError, Scale, score_answers


def make_answers(scale: Scale, scores: list[int]) -> dict[str, int]:
    assert len(scores) == len(scale.questions)
    return {question.id: score for question, score in zip(scale.questions, scores)}


def scores_with_total(total: int, question_count: int) -> list[int]:
    """把总分拆成每题的得分（每题最多 3 分），用于构造边界用例。"""
    scores: list[int] = []
    remaining = total
    for _ in range(question_count):
        score = min(remaining, 3)
        scores.append(score)
        remaining -= score
    assert remaining == 0
    return scores


def test_all_zero_phq9() -> None:
    result = score_answers(PHQ9, make_answers(PHQ9, [0] * 9))

    assert result.total_score == 0
    assert result.max_score == 27
    assert result.band.label == "无/最低"
    assert result.crisis_flag is False


def test_all_max_phq9() -> None:
    result = score_answers(PHQ9, make_answers(PHQ9, [3] * 9))

    assert result.total_score == 27
    assert result.band.label == "重度"
    assert result.crisis_flag is True


def test_mixed_answers_add_up() -> None:
    result = score_answers(PHQ9, make_answers(PHQ9, [0, 1, 2, 3, 0, 1, 2, 3, 0]))

    assert result.total_score == 12
    assert result.band.label == "中度"


@pytest.mark.parametrize(
    ("total", "label"),
    [
        (0, "无/最低"),
        (4, "无/最低"),
        (5, "轻度"),
        (9, "轻度"),
        (10, "中度"),
        (14, "中度"),
        (15, "中重度"),
        (19, "中重度"),
        (20, "重度"),
        (27, "重度"),
    ],
)
def test_phq9_band_boundaries(total: int, label: str) -> None:
    answers = make_answers(PHQ9, scores_with_total(total, len(PHQ9.questions)))

    result = score_answers(PHQ9, answers)

    assert result.total_score == total
    assert result.band.label == label


@pytest.mark.parametrize(
    ("total", "label"),
    [
        (0, "无/最低"),
        (4, "无/最低"),
        (5, "轻度"),
        (9, "轻度"),
        (10, "中度"),
        (14, "中度"),
        (15, "重度"),
        (21, "重度"),
    ],
)
def test_gad7_band_boundaries(total: int, label: str) -> None:
    answers = make_answers(GAD7, scores_with_total(total, len(GAD7.questions)))

    result = score_answers(GAD7, answers)

    assert result.total_score == total
    assert result.band.label == label


def test_phq9_positive_crisis_answer_sets_flag() -> None:
    answers = make_answers(PHQ9, [0] * 9)
    answers["q9"] = 1

    result = score_answers(PHQ9, answers)

    assert result.total_score == 1
    assert result.crisis_flag is True


def test_phq9_zero_crisis_answer_does_not_set_flag() -> None:
    result = score_answers(PHQ9, make_answers(PHQ9, [3] * 8 + [0]))

    assert result.crisis_flag is False


def test_gad7_never_sets_crisis_flag() -> None:
    result = score_answers(GAD7, make_answers(GAD7, [3] * 7))

    assert result.total_score == 21
    assert result.crisis_flag is False


def test_missing_question_raises() -> None:
    answers = make_answers(PHQ9, [0] * 9)
    del answers["q5"]

    with pytest.raises(AnswerValidationError, match="q5"):
        score_answers(PHQ9, answers)


def test_extra_question_raises() -> None:
    answers = make_answers(PHQ9, [0] * 9)
    answers["q10"] = 0

    with pytest.raises(AnswerValidationError, match="q10"):
        score_answers(PHQ9, answers)


@pytest.mark.parametrize("bad_index", [4, -1])
def test_option_index_out_of_range_raises(bad_index: int) -> None:
    answers = make_answers(PHQ9, [0] * 9)
    answers["q1"] = bad_index

    with pytest.raises(AnswerValidationError, match="q1"):
        score_answers(PHQ9, answers)
