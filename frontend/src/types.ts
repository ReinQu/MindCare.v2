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
