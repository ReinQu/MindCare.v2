"""M5：用量表报告 + RAG 资料生成更自然的解读。

LLM 是增强，不是单点故障：
- 危机报告不调 LLM；
- 检索不可用/没有资料/LLM 失败时，回退到 M2 已有的规则报告。
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.llm.client import LLMClient
from app.llm.errors import LLMError
from app.llm.prompts import (
    build_interpret_messages,
    clean_answer,
    sanitize_citation_markers,
)
from app.models import Assessment
from app.rag.errors import KnowledgeError
from app.rag.service import KnowledgeService
from app.rag.store import SearchHit
from app.reports import build_report
from app.scales import get_scale

TOP_K = 3


class InterpretError(Exception):
    """报告解读失败（非 LLM 故障）。"""


class AssessmentNotFoundError(InterpretError):
    """找不到对应的测评记录。"""


@dataclass(frozen=True)
class InterpretResult:
    interpretation: str
    citations: list[SearchHit]
    crisis: bool
    llm_used: bool


class InterpretService:
    def __init__(
        self,
        db: Session,
        knowledge: KnowledgeService,
        llm: LLMClient,
    ) -> None:
        self._db = db
        self._knowledge = knowledge
        self._llm = llm

    def interpret(self, assessment_id: int) -> InterpretResult:
        record = self._db.get(Assessment, assessment_id)
        if record is None:
            raise AssessmentNotFoundError(f"测评不存在: {assessment_id}")

        scale = get_scale(record.scale_id)
        if scale is None:
            raise InterpretError(f"测评引用的量表已不存在: {record.scale_id}")

        report = build_report(
            scale,
            total_score=record.total_score,
            max_score=record.max_score,
            band_label=record.band_label,
            crisis_flag=record.crisis_flag,
        )

        # 危机时不让模型改写报告，直接使用 M2 的规则版本。
        if record.crisis_flag:
            return InterpretResult(
                interpretation=report.interpretation,
                citations=[],
                crisis=True,
                llm_used=False,
            )

        query = f"{scale.name} {record.band_label} 自助建议"
        try:
            hits = self._knowledge.retrieve(query, top_k=TOP_K)
        except KnowledgeError:
            hits = []

        if not hits:
            return InterpretResult(
                interpretation=report.interpretation,
                citations=[],
                crisis=False,
                llm_used=False,
            )

        messages = build_interpret_messages(
            scale_name=scale.name,
            total_score=record.total_score,
            max_score=record.max_score,
            band_label=record.band_label,
            report=report,
            hits=hits,
        )
        try:
            text = self._llm.complete(messages, temperature=0.4)
        except LLMError:
            return InterpretResult(
                interpretation=report.interpretation,
                citations=[],
                crisis=False,
                llm_used=False,
            )

        return InterpretResult(
            interpretation=clean_answer(sanitize_citation_markers(text, len(hits))),
            citations=hits,
            crisis=False,
            llm_used=True,
        )
