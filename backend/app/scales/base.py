from dataclasses import dataclass


@dataclass(frozen=True)
class Option:
    text: str
    score: int


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    options: tuple[Option, ...]


@dataclass(frozen=True)
class Band:
    min_score: int
    max_score: int
    label: str


@dataclass(frozen=True)
class Scale:
    id: str
    name: str
    version: str
    description: str
    questions: tuple[Question, ...]
    bands: tuple[Band, ...]
    crisis_question_id: str | None = None

    @property
    def max_score(self) -> int:
        return sum(max(option.score for option in question.options) for question in self.questions)


@dataclass(frozen=True)
class ScoreResult:
    total_score: int
    max_score: int
    band: Band
    crisis_flag: bool


class AnswerValidationError(ValueError):
    """答案不完整或选项越界；接口层会把它转成 422。"""


def score_answers(scale: Scale, answers: dict[str, int]) -> ScoreResult:
    """把一份答案换算成分数、等级和危机标记。

    输入：
        scale:   量表定义（题目、选项分值、分级区间）。
        answers: 题号 -> 选项下标，例如 {"q1": 1, "q2": 0, ...}。

    输出：
        ScoreResult(total_score, max_score, band, crisis_flag)。

    需要处理的情况（不满足时抛 AnswerValidationError）：
        - 答案的题号集合与量表的题目集合不一致（缺题或多题）；
        - 某个下标不在该题选项范围内（例如传了 4）。

    提示：
        - 总分 = 每题所选选项的 score 之和；
        - band = 覆盖 total_score 的那个分级区间；
        - crisis_flag = 量表设置了 crisis_question_id 且该题得分 > 0。
    """
    expected_ids = {question.id for question in scale.questions}
    provided_ids = set(answers)
    if provided_ids != expected_ids:
        missing = sorted(expected_ids - provided_ids)
        extra = sorted(provided_ids - expected_ids)
        messages = []
        if missing:
            messages.append(f"缺少题目: {', '.join(missing)}")
        if extra:
            messages.append(f"未知题目: {', '.join(extra)}")
        raise AnswerValidationError("；".join(messages))

    option_scores: dict[str, int] = {}
    for question in scale.questions:
        index = answers[question.id]
        # options[-1] 在 Python 里会取到最后一个选项，所以必须同时检查下界。
        if not 0 <= index < len(question.options):
            raise AnswerValidationError(
                f"题目 {question.id} 的选项下标 {index} 超出范围 0~{len(question.options) - 1}"
            )
        option_scores[question.id] = question.options[index].score

    total_score = sum(option_scores.values())

    band = next(
        (band for band in scale.bands if band.min_score <= total_score <= band.max_score),
        None,
    )
    if band is None:
        # 答案校验已经通过，走到这里说明是量表定义有缺口，属于程序错误而不是用户输入错误。
        raise ValueError(f"量表 {scale.id} 的分级区间未覆盖总分 {total_score}")

    crisis_flag = False
    if scale.crisis_question_id is not None:
        crisis_flag = option_scores[scale.crisis_question_id] > 0

    return ScoreResult(
        total_score=total_score,
        max_score=scale.max_score,
        band=band,
        crisis_flag=crisis_flag,
    )
