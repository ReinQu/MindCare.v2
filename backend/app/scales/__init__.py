from app.scales.base import (
    AnswerValidationError,
    Band,
    Option,
    Question,
    Scale,
    ScoreResult,
    score_answers,
)
from app.scales.gad7 import GAD7
from app.scales.phq9 import PHQ9

__all__ = [
    "AnswerValidationError",
    "Band",
    "GAD7",
    "Option",
    "PHQ9",
    "Question",
    "SCALES",
    "Scale",
    "ScoreResult",
    "get_scale",
    "score_answers",
]

SCALES: dict[str, Scale] = {scale.id: scale for scale in (PHQ9, GAD7)}


def get_scale(scale_id: str) -> Scale | None:
    return SCALES.get(scale_id)
