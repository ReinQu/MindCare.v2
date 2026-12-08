export interface ScaleSummary {
  id: string
  name: string
  question_count: number
  max_score: number
}

export interface Question {
  id: string
  text: string
  options: string[]
}

export interface ScaleDetail {
  id: string
  name: string
  version: string
  description: string
  questions: Question[]
}

export interface CrisisResource {
  name: string
  phone: string
}

export interface Report {
  template_version: string
  headline: string
  interpretation: string
  suggestions: string[]
  crisis_alert: string | null
  resources: CrisisResource[]
  disclaimer: string
}

export interface AssessmentReport {
  id: number
  scale_id: string
  scale_version: string
  total_score: number
  max_score: number
  band: { min_score: number; max_score: number; label: string }
  crisis_flag: boolean
  created_at: string
  report: Report
}

export interface AssessmentSummary {
  id: number
  scale_id: string
  scale_name: string
  total_score: number
  max_score: number
  band_label: string
  crisis_flag: boolean
  created_at: string
}

export interface AssessmentList {
  items: AssessmentSummary[]
  total: number
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface Citation {
  index: number
  chunk_id: string
  title: string
  section: string
  source: string
  score: number
  section_index?: number
}

export interface ChatResponse {
  answer: string
  citations: Citation[]
  crisis: boolean
  grounded: boolean
  resources: CrisisResource[]
  disclaimer: string
  session_id?: string | null
}

export interface ChatMessageRecord {
  id: number
  role: 'user' | 'assistant'
  content: string
  citations: Citation[]
  grounded: boolean | null
  crisis: boolean
  resources: CrisisResource[]
  created_at: string
}

export interface ChatSession {
  id: string
  title: string | null
  created_at: string
  updated_at: string
  message_count: number
}

export interface ChatSessionDetail extends ChatSession {
  messages: ChatMessageRecord[]
}

export interface ChatSessionList {
  items: ChatSession[]
  total: number
}

export interface ChatStreamMeta {
  citations: Citation[]
  grounded: boolean
  crisis: boolean
  resources: CrisisResource[]
  session_id: string | null
  disclaimer: string
}

export interface ChatStreamDelta {
  text: string
}

export interface ChatStreamDone extends ChatStreamMeta {
  answer: string
  persisted: boolean
}

export interface ChatStreamError {
  message: string
  code: string
}

export interface InterpretResponse {
  interpretation: string
  citations: Citation[]
  crisis: boolean
  llm_used: boolean
  disclaimer: string
}

export interface ProviderSpec {
  id: string
  label: string
  protocol: string
  default_base_url: string
  default_model: string
  models: string[]
  requires_key: boolean
}

export interface LLMSettings {
  provider: string
  base_url: string
  model: string
  has_api_key: boolean
  api_key_masked: string
  timeout_seconds: number
  providers: ProviderSpec[]
}

export interface LLMSettingsUpdate {
  provider: string
  base_url: string
  model: string
  api_key?: string | null
  clear_api_key?: boolean
  timeout_seconds?: number | null
}

export interface LLMTestRequest {
  provider?: string | null
  base_url?: string | null
  model?: string | null
  api_key?: string | null
  timeout_seconds?: number | null
}

export interface LLMTestResult {
  ok: boolean
  provider: string
  model: string
  latency_ms: number
  reply_preview: string | null
  error: string | null
}

export interface UsageRecord {
  timestamp: string
  provider: string
  model: string
  stream: boolean
  ttft_ms: number | null
  total_ms: number
  prompt_tokens: number | null
  completion_tokens: number | null
  ok: boolean
  error_code: string | null
}

export interface UsageList {
  items: UsageRecord[]
  total: number
}

export interface ExploreScaleSummary {
  kind: string
  name: string
  subtitle: string
  version: string
  question_count: number
  dimension_count: number
}

export interface ExploreQuestion {
  id: string
  dimension_id: string
  text: string
}

export interface ExploreDimensionDef {
  id: string
  name: string
  short_label: string
  protective_role: string
  potential_cost: string
}

export interface ExploreScaleDetail {
  kind: string
  name: string
  subtitle: string
  version: string
  description: string
  options: string[]
  dimensions: ExploreDimensionDef[]
  questions: ExploreQuestion[]
  disclaimer: string
  unreviewed_notice: string
}

export interface ExploreDimensionResult {
  id: string
  name: string
  short_label: string
  average: number
  level: '低' | '中' | '高'
  item_count: number
  protective_role: string
  potential_cost: string
  note: string
}

export interface ExploreAssessment {
  id: number
  kind: string
  scale_name: string
  version: string
  dimensions: ExploreDimensionResult[]
  summary_label: string
  summary_note: string
  disclaimer: string
  unreviewed_notice: string
  created_at: string
}

export interface ExploreAssessmentList {
  items: ExploreAssessment[]
  total: number
}

export interface ExplorePrompt {
  id: string
  title: string
  subtitle: string
  placeholder: string
}

export interface ExploreReflectionStructured {
  empathy_ack: string
  observations: string[]
  micro_experiment: string
  open_question: string
  support_note: string | null
}

export interface ExploreReflection {
  id: number
  prompt_id: string
  prompt_title: string
  text: string
  assessment_id: number | null
  structured_output: ExploreReflectionStructured
  citations: Citation[]
  crisis: boolean
  resources: CrisisResource[]
  llm_used: boolean
  disclaimer: string
  unreviewed_notice: string
  created_at: string
}

export interface ExploreReflectionList {
  items: ExploreReflection[]
  total: number
}

export interface KnowledgeHit {
  chunk_id: string
  text: string
  score: number
  source: string
  title: string
  section: string
  chunk_index: number
  section_index: number
}

export interface KnowledgeSearchResult {
  query: string
  items: KnowledgeHit[]
  total: number
}

export interface WikiScaleLink {
  label: string
  to: string
}

export interface WikiArticleSection {
  index: number
  anchor: string
  title: string
  markdown: string
}

export interface WikiArticleSummary {
  slug: string
  source: string
  title: string
  summary: string
  tags: string[]
  section_count: number
  updated_at: string
}

export interface WikiArticleList {
  items: WikiArticleSummary[]
  total: number
}

export interface WikiArticleDetail {
  slug: string
  source: string
  title: string
  summary: string
  tags: string[]
  updated_at: string
  sections: WikiArticleSection[]
  related: WikiArticleSummary[]
  scale_links: WikiScaleLink[]
}

export interface TrendPoint {
  id: number
  created_at: string
  total_score: number
  max_score: number
  band_label: string
  crisis_flag: boolean
}

export interface TrendReferenceLine {
  score: number
  label: string
}

export interface TrendSummary {
  count: number
  latest_score: number | null
  previous_score: number | null
  delta: number | null
  direction: 'improved' | 'stable' | 'worsened' | 'insufficient'
}

export interface TrendAnalysis {
  level: 'calm' | 'watch' | 'priority'
  headline: string
  overview: string
  suggestions: string[]
  crisis_reminder: string | null
}

export interface TrendResponse {
  scale_id: string
  scale_name: string
  max_score: number
  points: TrendPoint[]
  reference_lines: TrendReferenceLine[]
  summary: TrendSummary
  analysis?: TrendAnalysis | null
}

export interface TrendAiAnalysis {
  scale_id: string
  scale_name: string
  analysis: string
  citations: Citation[]
  crisis: boolean
  llm_used: boolean
  disclaimer: string
}

export interface DataClearResult {
  assessments: number
  chat_sessions: number
  chat_messages: number
  explore_assessments: number
  explore_reflections: number
  total_deleted: number
}
