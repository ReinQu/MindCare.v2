from fastapi import APIRouter, HTTPException

from app.scales import SCALES, get_scale
from app.schemas import QuestionOut, ScaleDetail, ScaleSummary

router = APIRouter(prefix="/api/scales", tags=["scales"])


@router.get("", response_model=list[ScaleSummary])
def list_scales() -> list[ScaleSummary]:
    return [
        ScaleSummary(
            id=scale.id,
            name=scale.name,
            question_count=len(scale.questions),
            max_score=scale.max_score,
        )
        for scale in SCALES.values()
    ]


@router.get("/{scale_id}", response_model=ScaleDetail)
def get_scale_detail(scale_id: str) -> ScaleDetail:
    scale = get_scale(scale_id)
    if scale is None:
        raise HTTPException(status_code=404, detail=f"未知量表: {scale_id}")

    return ScaleDetail(
        id=scale.id,
        name=scale.name,
        version=scale.version,
        description=scale.description,
        questions=[
            QuestionOut(
                id=question.id,
                text=question.text,
                options=[option.text for option in question.options],
            )
            for question in scale.questions
        ],
    )
