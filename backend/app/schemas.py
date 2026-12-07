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


class ChatSessionUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=80)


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


class ChatSessionListOut(BaseModel):
    items: list[ChatSessionOut]
    total: int


class ChatSessionDetail(ChatSessionOut):
    messages: list[ChatMessageOut]


class InterpretResponse(BaseModel):
    interpretation: str
    citations: list[CitationOut]
    crisis: bool
    llm_used: bool
    disclaimer: str


class ProviderSpecOut(BaseModel):
    id: str
    label: str
    protocol: str
    default_base_url: str
    default_model: str
    models: list[str]
    requires_key: bool


class LLMSettingsOut(BaseModel):
    provider: str
    base_url: str
    model: str
    has_api_key: bool
    api_key_masked: str
    timeout_seconds: float
    providers: list[ProviderSpecOut]


class LLMSettingsUpdate(BaseModel):
    provider: str = Field(min_length=1, max_length=32)
    base_url: str = Field(default="", max_length=300)
    model: str = Field(min_length=1, max_length=120)
    api_key: str | None = Field(default=None, max_length=256)
    clear_api_key: bool = False
    timeout_seconds: float | None = Field(default=None, gt=0, le=300)


class LLMTestRequest(BaseModel):
    provider: str | None = Field(default=None, max_length=32)
    base_url: str | None = Field(default=None, max_length=300)
    model: str | None = Field(default=None, max_length=120)
    api_key: str | None = Field(default=None, max_length=256)
    timeout_seconds: float | None = Field(default=None, gt=0, le=300)


class LLMTestOut(BaseModel):
    ok: bool
    provider: str
    model: str
    latency_ms: float
    reply_preview: str | None = None
    error: str | None = None


class UsageRecordOut(BaseModel):
    timestamp: str
    provider: str
    model: str
    stream: bool
    ttft_ms: float | None
    total_ms: float
    prompt_tokens: int | None
    completion_tokens: int | None
    ok: bool
    error_code: str | None = None


class UsageListOut(BaseModel):
    items: list[UsageRecordOut]
    total: int
