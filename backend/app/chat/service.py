"""问答编排：安全 → 检索 → prompt → LLM（同步/流式）→ 引用校验。"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator, Sequence

from app.chat.types import ChatResult, ChatTurn, PreparedChat
from app.config import get_settings
from app.llm.client import LLMClient, get_llm_client
from app.llm.prompts import (
    build_chat_messages,
    build_general_chat_messages,
    clean_answer,
    sanitize_citation_markers,
)
from app.rag.service import KnowledgeService, get_knowledge_service
from app.rag.store import SearchHit
from app.safety import CRISIS_CHAT_REPLY, detect_crisis
from app.schemas import CitationOut

TOP_K = 4
MAX_HISTORY_MESSAGES = 12  # 约 6 轮 user/assistant


class ChatService:
    def __init__(
        self,
        knowledge: KnowledgeService,
        llm: LLMClient | None = None,
        *,
        llm_provider: Callable[[], LLMClient] | None = None,
        min_score: float = 0.55,
        temperature: float = 0.3,
    ) -> None:
        self._knowledge = knowledge
        self._llm = llm
        self._llm_provider = llm_provider or get_llm_client
        self._min_score = min_score
        self._temperature = temperature

    def _resolve_llm(self) -> LLMClient:
        # 生产环境每次动态取当前客户端以支持 /settings 热切换；测试直接传固定 llm 实例时保持兼容。
        if self._llm is not None:
            return self._llm
        return self._llm_provider()

    def prepare(self, question: str, history: Sequence[ChatTurn]) -> PreparedChat:
        """执行开流前的所有确定性步骤：空校验 → 危机规则 → RAG 检索 → 拼 Prompt。"""
        text = question.strip()
        if not text:
            raise ValueError("问题不能为空")

        # 危机响应必须确定、即时，不能依赖检索是否碰巧命中。
        if detect_crisis(text):
            return PreparedChat(
                question=text,
                messages=[],
                citations=[],
                crisis=True,
                grounded=False,
                fixed_answer=CRISIS_CHAT_REPLY,
            )

        hits = self._knowledge.retrieve(text, top_k=TOP_K)
        # Chroma 只要索引非空就会返回 top-k，所以要看分数决定是否真的用资料。
        relevant = [hit for hit in hits if hit.score >= self._min_score]

        trimmed = list(history)[-MAX_HISTORY_MESSAGES:]
        history_dicts = [
            {"role": turn.role, "content": turn.content}
            for turn in trimmed
            if turn.role in {"user", "assistant"} and turn.content.strip()
        ]

        if relevant:
            messages = build_chat_messages(text, relevant, history_dicts)
        else:
            # 资料不够相关时退回通用回答；前端会明确提示“没有知识库依据”。
            messages = build_general_chat_messages(text, history_dicts)

        return PreparedChat(
            question=text,
            messages=messages,
            citations=relevant,
            crisis=False,
            grounded=bool(relevant),
        )

    @staticmethod
    def finalize_answer(raw_answer: str, prepared: PreparedChat) -> str:
        if prepared.crisis and prepared.fixed_answer is not None:
            return prepared.fixed_answer
        return clean_answer(sanitize_citation_markers(raw_answer, len(prepared.citations)))

    def answer(self, question: str, history: Sequence[ChatTurn]) -> ChatResult:
        prepared = self.prepare(question, history)
        if prepared.crisis and prepared.fixed_answer is not None:
            return ChatResult(
                answer=prepared.fixed_answer,
                citations=[],
                crisis=True,
                grounded=False,
            )

        raw = self._resolve_llm().complete(prepared.messages, temperature=self._temperature)
        cleaned = self.finalize_answer(raw, prepared)
        return ChatResult(
            answer=cleaned,
            citations=prepared.citations,
            crisis=False,
            grounded=prepared.grounded,
        )

    def stream_tokens(self, prepared: PreparedChat) -> Iterator[str]:
        """基于 prepare() 结果产出流式文本分片；危机命中时不调用 LLM。"""
        if prepared.crisis and prepared.fixed_answer is not None:
            yield prepared.fixed_answer
            return
        yield from self._resolve_llm().stream(prepared.messages, temperature=self._temperature)


def to_citation_list(hits: Sequence[SearchHit]) -> list[CitationOut]:
    return [
        CitationOut(
            index=index,
            chunk_id=hit.chunk_id,
            title=hit.title,
            section=hit.section,
            source=hit.source,
            score=hit.score,
            section_index=hit.section_index,
        )
        for index, hit in enumerate(hits, start=1)
    ]


_service: ChatService | None = None
_service_lock = threading.Lock()


def get_chat_service() -> ChatService:
    global _service
    if _service is None:
        with _service_lock:
            if _service is None:
                _service = ChatService(
                    get_knowledge_service(),
                    llm_provider=get_llm_client,
                    min_score=get_settings().chat_min_score,
                )
    return _service
