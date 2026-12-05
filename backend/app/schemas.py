from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ScaleSummary(BaseModel):
    id: str
    name: str
    question_count: int
    max_score: int


class QuestionOut(BaseModel):
    id: str
    text: str
    options: list[str]


class ScaleDetail(BaseModel):
    id: str
    name: str
    version: str
    description: str
    questions: list[QuestionOut]


class AssessmentCreate(BaseModel):
    scale_id: str
    answers: dict[str, int]


class BandOut(BaseModel):
    min_score: int
    max_score: int
    label: str


class AssessmentOut(BaseModel):
    id: int
    scale_id: str
    scale_version: str
    total_score: int
    max_score: int
    band: BandOut
    crisis_flag: bool
    created_at: datetime


class CrisisResourceOut(BaseModel):
    name: str
    phone: str


class ReportOut(BaseModel):
    template_version: str
    headline: str
    interpretation: str
    suggestions: list[str]
    crisis_alert: str | None
    resources: list[CrisisResourceOut]
    disclaimer: str


class AssessmentReportOut(AssessmentOut):
    report: ReportOut


class AssessmentSummaryOut(BaseModel):
    id: int
    scale_id: str
    scale_name: str
    total_score: int
    max_score: int
    band_label: str
    crisis_flag: bool
    created_at: datetime


class AssessmentListOut(BaseModel):
    items: list[AssessmentSummaryOut]
    total: int


class KnowledgeHitOut(BaseModel):
    chunk_id: str
    text: str
    score: float
    source: str
    title: str
    section: str
    chunk_index: int


class KnowledgeSearchOut(BaseModel):
    query: str
    items: list[KnowledgeHitOut]
    total: int


class ChatMessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    history: list[ChatMessageIn] = Field(default_factory=list)
    session_id: str | None = Field(default=None, max_length=36)


class CitationOut(BaseModel):
    index: int
    chunk_id: str
    title: str
    section: str
    source: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    citations: list[CitationOut]
    crisis: bool
    grounded: bool
    resources: list[CrisisResourceOut]
    disclaimer: str
    session_id: str | None = None


class ChatSessionCreate(BaseModel):
    title: str | None = Field(default=None, max_length=80)


class ChatMessageOut(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    content: str
    citations: list[CitationOut] = Field(default_factory=list)
    grounded: bool | None = None
    crisis: bool = False
    resources: list[CrisisResourceOut] = Field(default_factory=list)
    created_at: datetime


class ChatSessionOut(BaseModel):
    id: str
    title: str | None
    created_at: datetime
    updated_at: datetime
    message_count: int


class ChatSessionDetail(ChatSessionOut):
    messages: list[ChatMessageOut]


class InterpretResponse(BaseModel):
    interpretation: str
    citations: list[CitationOut]
    crisis: bool
    llm_used: bool
    disclaimer: str
