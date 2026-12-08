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
    section_index: int = 0


class KnowledgeSearchOut(BaseModel):
    query: str
    items: list[KnowledgeHitOut]
    total: int


class WikiScaleLinkOut(BaseModel):
    label: str
    to: str


class WikiArticleSectionOut(BaseModel):
    index: int
    anchor: str
    title: str
    markdown: str


class WikiArticleSummaryOut(BaseModel):
    slug: str
    source: str
    title: str
    summary: str
    tags: list[str]
    section_count: int
    updated_at: str


class WikiArticleListOut(BaseModel):
    items: list[WikiArticleSummaryOut]
    total: int


class WikiArticleDetailOut(BaseModel):
    slug: str
    source: str
    title: str
    summary: str
    tags: list[str]
    updated_at: str
    sections: list[WikiArticleSectionOut]
    related: list[WikiArticleSummaryOut]
    scale_links: list[WikiScaleLinkOut]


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
    section_index: int = 0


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


class ExploreScaleSummaryOut(BaseModel):
    kind: str
    name: str
    subtitle: str
    version: str
    question_count: int
    dimension_count: int


class ExploreQuestionOut(BaseModel):
    id: str
    dimension_id: str
    text: str


class ExploreDimensionDefOut(BaseModel):
    id: str
    name: str
    short_label: str
    protective_role: str
    potential_cost: str


class ExploreScaleDetailOut(BaseModel):
    kind: str
    name: str
    subtitle: str
    version: str
    description: str
    options: list[str]
    dimensions: list[ExploreDimensionDefOut]
    questions: list[ExploreQuestionOut]
    disclaimer: str
    unreviewed_notice: str


class ExploreAssessmentCreate(BaseModel):
    kind: str = Field(min_length=1, max_length=32)
    answers: dict[str, int]


class ExploreDimensionResultOut(BaseModel):
    id: str
    name: str
    short_label: str
    average: float
    level: Literal["低", "中", "高"]
    item_count: int
    protective_role: str
    potential_cost: str
    note: str


class ExploreAssessmentOut(BaseModel):
    id: int
    kind: str
    scale_name: str
    version: str
    dimensions: list[ExploreDimensionResultOut]
    summary_label: str
    summary_note: str
    disclaimer: str
    unreviewed_notice: str
    created_at: datetime


class ExploreAssessmentListOut(BaseModel):
    items: list[ExploreAssessmentOut]
    total: int


class ExplorePromptOut(BaseModel):
    id: str
    title: str
    subtitle: str
    placeholder: str


class ExploreReflectionCreate(BaseModel):
    prompt_id: str = Field(min_length=1, max_length=32)
    text: str = Field(min_length=1, max_length=2000)
    assessment_id: int | None = None


class ExploreReflectionStructuredOut(BaseModel):
    empathy_ack: str
    observations: list[str]
    micro_experiment: str
    open_question: str
    support_note: str | None = None


class ExploreReflectionOut(BaseModel):
    id: int
    prompt_id: str
    prompt_title: str
    text: str
    assessment_id: int | None = None
    structured_output: ExploreReflectionStructuredOut
    citations: list[CitationOut] = Field(default_factory=list)
    crisis: bool = False
    resources: list[CrisisResourceOut] = Field(default_factory=list)
    llm_used: bool = False
    disclaimer: str
    unreviewed_notice: str
    created_at: datetime


class ExploreReflectionListOut(BaseModel):
    items: list[ExploreReflectionOut]
    total: int


class TrendPointOut(BaseModel):
    id: int
    created_at: datetime
    total_score: int
    max_score: int
    band_label: str
    crisis_flag: bool


class TrendReferenceLineOut(BaseModel):
    score: int
    label: str


class TrendSummaryOut(BaseModel):
    count: int
    latest_score: int | None
    previous_score: int | None
    delta: int | None
    direction: Literal["improved", "stable", "worsened", "insufficient"]


class TrendAnalysisOut(BaseModel):
    level: Literal["calm", "watch", "priority"]
    headline: str
    overview: str
    suggestions: list[str]
    crisis_reminder: str | None = None


class TrendResponseOut(BaseModel):
    scale_id: str
    scale_name: str
    max_score: int
    points: list[TrendPointOut]
    reference_lines: list[TrendReferenceLineOut]
    summary: TrendSummaryOut
    analysis: TrendAnalysisOut | None = None


class TrendAiAnalysisRequest(BaseModel):
    scale_id: str = Field(default="phq9", min_length=1, max_length=32)
    limit: int = Field(default=30, ge=2, le=100)


class TrendAiAnalysisOut(BaseModel):
    scale_id: str
    scale_name: str
    analysis: str
    citations: list[CitationOut]
    crisis: bool
    llm_used: bool
    disclaimer: str


class DataClearOut(BaseModel):
    assessments: int
    chat_sessions: int
    chat_messages: int
    explore_assessments: int
    explore_reflections: int
    total_deleted: int
