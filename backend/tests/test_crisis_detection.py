import pytest

from app.safety import detect_crisis


@pytest.mark.parametrize(
    "text",
    [
        "我不想活了",
        "我想死",
        "最近总觉得活着没意思",
        "我朋友说不想活了",
        "我想伤害自己",
        "我想自残",
        "他让我去死",
        "我不想死，但也不想活",
        "我最近总有自杀式想法",
        "我想轻生",
        "我想自尽",
        "我想了结自己",
        "我不想醒来了",
    ],
)
def test_detects_crisis_signals(text: str) -> None:
    assert detect_crisis(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "我不想死",
        "我不想自杀",
        "我没有想死",
        "我不想伤害自己",
        "我不想干活",
        "我想死你了",
        "自杀式加班",
        "我想去死皮",
        "今天差点被车撞死",
        "这部电影的结局很悲伤",
    ],
)
def test_does_not_flag_non_crisis_phrases(text: str) -> None:
    assert detect_crisis(text) is False
