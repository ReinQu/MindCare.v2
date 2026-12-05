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

export interface InterpretResponse {
  interpretation: string
  citations: Citation[]
  crisis: boolean
  llm_used: boolean
  disclaimer: string
}
