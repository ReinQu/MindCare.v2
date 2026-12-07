"""M11：动力学启发的自我探索模块（非诊断、非治疗）。"""

from app.explore.reflect import (
    EXPLORE_REFLECT_SYSTEM_PROMPT,
    FORBIDDEN_REFLECTION_TERMS,
    ExploreReflectionPayload,
    ExploreReflectionService,
    ReflectionGuardrailError,
    ReflectionPromptCard,
    ReflectionResult,
    get_explore_reflection_service,
    get_reflection_prompt,
    list_reflection_prompts,
    parse_and_validate_reflection,
)
from app.explore.scales import (
    EXPLORE_DISCLAIMER,
    EXPLORE_UNREVIEWED_NOTICE,
    ExploreDimensionDef,
    ExploreQuestion,
    ExploreScale,
    get_explore_scale,
    list_explore_scales,
)
from app.explore.scoring import (
    DimensionResult,
    ExploreScoreResult,
    ExploreValidationError,
    score_explore_scale,
)

__all__ = [
    "DimensionResult",
    "EXPLORE_DISCLAIMER",
    "EXPLORE_UNREVIEWED_NOTICE",
    "ExploreDimensionDef",
    "ExploreQuestion",
    "ExploreScale",
    "ExploreScoreResult",
    "ExploreValidationError",
    "get_explore_scale",
    "list_explore_scales",
    "score_explore_scale",
]
