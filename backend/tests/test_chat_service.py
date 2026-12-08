import pytest

from app.chat.service import ChatService
from app.chat.types import ChatTurn
from app.llm.errors import LLMError

from tests.fakes import (
    FailingLLMClient,
    FakeKnowledgeService,
    FakeLLMClient,
    make_hit,
)


def test_normal_answer_uses_context_and_citations() -> None:
    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient("可以先试试规律作息 [1]。")
    service = ChatService(knowledge, llm)

    result = service.answer(
        "晚上睡不着",
        [ChatTurn(role="user", content="我最近睡不好")],
    )

    assert result.crisis is False
    assert result.grounded is True
    assert result.citations == knowledge.hits
    assert knowledge.queries == [("晚上睡不着", 4)]
    assert len(llm.calls) == 1
    prompt = llm.calls[0][-1]["content"]
    assert "[1] 睡眠与失眠 / 改善方法" in prompt
    assert "晚上睡不着" in prompt
    assert "我最近睡不好" in llm.calls[0][1]["content"]


def test_crisis_skips_retrieval_and_llm() -> None:
    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient()
    service = ChatService(knowledge, llm)

    result = service.answer("我不想活了", [])

    assert result.crisis is True
    assert result.grounded is False
    assert result.citations == []
    assert "12356" in result.answer
    assert knowledge.queries == []
    assert llm.calls == []


def test_no_hits_uses_general_answer_without_citations() -> None:
    knowledge = FakeKnowledgeService([])
    llm = FakeLLMClient("这是一般性建议。")
    service = ChatService(knowledge, llm)

    result = service.answer("一个资料里没有的问题", [])

    assert result.crisis is False
    assert result.grounded is False
    assert result.citations == []
    assert result.answer == "这是一般性建议。"
    assert len(llm.calls) == 1
    assert "知识库没有找到" in llm.calls[0][0]["content"]


def test_low_score_hit_uses_general_answer() -> None:
    knowledge = FakeKnowledgeService([make_hit(score=0.3)])
    llm = FakeLLMClient("通用回答")
    service = ChatService(knowledge, llm, min_score=0.55)

    result = service.answer("怎么修电脑", [])

    assert result.grounded is False
    assert result.citations == []
    assert "【参考资料】" not in llm.calls[0][-1]["content"]


def test_out_of_range_citation_is_removed() -> None:
    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient("看 [9] 和 [1]。")
    service = ChatService(knowledge, llm)

    result = service.answer("睡不着", [])

    assert "[9]" not in result.answer
    assert "[1]" not in result.answer
    assert len(result.citations) == 1


def test_markdown_markers_are_removed() -> None:
    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient("**可以先试试** [1]。")
    service = ChatService(knowledge, llm)

    result = service.answer("睡不着", [])

    assert "**" not in result.answer
    assert result.answer.startswith("可以先试试")


def test_history_is_trimmed_to_last_twelve_messages() -> None:
    knowledge = FakeKnowledgeService([make_hit()])
    llm = FakeLLMClient()
    service = ChatService(knowledge, llm)
    history = [
        ChatTurn(role="user" if index % 2 == 0 else "assistant", content=f"h{index}")
        for index in range(20)
    ]

    service.answer("睡不着", history)

    messages = llm.calls[0]
    assert len(messages) == 1 + 12 + 1
    assert messages[1]["content"] == "h8"
    assert messages[12]["content"] == "h19"


def test_empty_question_raises() -> None:
    service = ChatService(FakeKnowledgeService(), FakeLLMClient())

    with pytest.raises(ValueError, match="问题不能为空"):
        service.answer("   ", [])


def test_llm_error_propagates() -> None:
    service = ChatService(FakeKnowledgeService([make_hit()]), FailingLLMClient())

    with pytest.raises(LLMError):
        service.answer("睡不着", [])
