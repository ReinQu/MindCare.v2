from app.llm.prompts import (
    build_chat_messages,
    build_general_chat_messages,
    build_interpret_messages,
    cited_indices,
    clean_answer,
    sanitize_citation_markers,
    strip_citation_markers,
)
from app.schemas import ReportOut

from tests.fakes import make_hit


def test_chat_prompt_contains_history_context_and_question() -> None:
    hits = [
        make_hit(chunk_id="c1", title="睡眠与失眠", section="改善方法"),
        make_hit(chunk_id="c2", title="焦虑", section="呼吸", score=0.7),
    ]
    history = [
        {"role": "user", "content": "我最近睡不好"},
        {"role": "assistant", "content": "听起来很累"},
    ]

    messages = build_chat_messages("晚上睡不着怎么办", hits, history)

    assert messages[0]["role"] == "system"
    assert "不诊断" in messages[0]["content"]
    assert "只根据【参考资料】" in messages[0]["content"]
    assert "不要补充资料里没有的具体数字" in messages[0]["content"]
    assert "纯文本" in messages[0]["content"]
    assert messages[1] == history[0]
    assert messages[2] == history[1]
    assert messages[-1]["role"] == "user"
    assert "[1] 睡眠与失眠 / 改善方法" in messages[-1]["content"]
    assert "[2] 焦虑 / 呼吸" in messages[-1]["content"]
    assert "晚上睡不着怎么办" in messages[-1]["content"]


def test_interpret_prompt_contains_report_and_context() -> None:
    report = ReportOut(
        template_version="1.0",
        headline="PHQ-9 筛查结果：中度（10/27 分）",
        interpretation="本次筛查提示可能存在中度抑郁症状。",
        suggestions=["建议预约心理咨询师。"],
        crisis_alert=None,
        resources=[],
        disclaimer="仅供参考。",
    )
    hits = [make_hit(title="压力与睡眠", section="可以怎么做")]

    messages = build_interpret_messages(
        scale_name="PHQ-9 抑郁症筛查量表",
        total_score=10,
        max_score=27,
        band_label="中度",
        report=report,
        hits=hits,
    )

    assert messages[0]["role"] == "system"
    assert "量表分数只是参考" in messages[0]["content"]
    assert "PHQ-9 抑郁症筛查量表" in messages[1]["content"]
    assert "10/27" in messages[1]["content"]
    assert "建议预约心理咨询师。" in messages[1]["content"]
    assert "[1] 压力与睡眠 / 可以怎么做" in messages[1]["content"]


def test_general_prompt_has_no_context_and_no_citation_markers() -> None:
    messages = build_general_chat_messages(
        "怎么修电脑",
        [{"role": "user", "content": "你好"}],
    )

    assert "知识库没有找到" in messages[0]["content"]
    assert "不编造" in messages[0]["content"]
    assert messages[1] == {"role": "user", "content": "你好"}
    assert messages[-1] == {"role": "user", "content": "怎么修电脑"}
    assert "【参考资料】" not in messages[-1]["content"]


def test_sanitize_removes_out_of_range_markers() -> None:
    assert sanitize_citation_markers("看 [1] 和 [9]", 2) == "看 [1] 和 "
    assert cited_indices("看 [2] [1] [9] [1]", 2) == [1, 2]


def test_strip_citation_markers_keeps_numbered_lists() -> None:
    raw = "1. 先深呼吸[1]。\n2. 缓一缓再聊[2][12]。"
    assert strip_citation_markers(raw) == "1. 先深呼吸。\n2. 缓一缓再聊。"


def test_clean_answer_removes_markdown_markers() -> None:
    assert clean_answer("**你好**\n# 标题\n> 引用") == "你好\n标题\n引用"
