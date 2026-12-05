"""问答编排：安全 → 检索 → prompt → LLM → 引用校验。"""

from __future__ import annotations

import threading
from collections.abc import Sequence

from app.chat.types import ChatResult, ChatTurn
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
        llm: LLMClient,
        *,
        min_score: float = 0.55,
        temperature: float = 0.3,
    ) -> None:
        self._knowledge = knowledge
        self._llm = llm
        self._min_score = min_score
        self._temperature = temperature

    def answer(self, question: str, history: Sequence[ChatTurn]) -> ChatResult:
        text = question.strip()
        if not text:
            raise ValueError("问题不能为空")

        # 危机响应必须确定、即时，不能依赖检索是否碰巧命中。
        if detect_crisis(text):
            return ChatResult(
                answer=CRISIS_CHAT_REPLY,
                citations=[],
                crisis=True,
                grounded=False,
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

        answer = self._llm.complete(messages, temperature=self._temperature)
        answer = clean_answer(sanitize_citation_markers(answer, len(relevant)))
        return ChatResult(
            answer=answer,
            citations=relevant,
            crisis=False,
            grounded=bool(relevant),
        )


def to_citation_list(hits: Sequence[SearchHit]) -> list[CitationOut]:
    return [
        CitationOut(
            index=index,
            chunk_id=hit.chunk_id,
            title=hit.title,
            section=hit.section,
            source=hit.source,
            score=hit.score,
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
                    get_llm_client(),
                    min_score=get_settings().chat_min_score,
                )
    return _service
