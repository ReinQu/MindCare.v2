import type {
  AssessmentList,
  AssessmentReport,
  ChatMessage,
  ChatResponse,
  ChatSession,
  ChatSessionDetail,
  ChatSessionList,
  ChatStreamDelta,
  ChatStreamDone,
  ChatStreamError,
  ChatStreamMeta,
  DataClearResult,
  ExploreAssessment,
  ExploreAssessmentList,
  ExplorePrompt,
  ExploreReflection,
  ExploreReflectionList,
  ExploreScaleDetail,
  ExploreScaleSummary,
  InterpretResponse,
  KnowledgeSearchResult,
  LLMSettings,
  LLMSettingsUpdate,
  LLMTestRequest,
  LLMTestResult,
  ScaleDetail,
  ScaleSummary,
  TrendAiAnalysis,
  TrendResponse,
  UsageList,
  WikiArticleDetail,
  WikiArticleList,
} from './types'
import { extractSseEvents } from './utils/sse'

const API_BASE = '/api'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function parseErrorMessage(response: Response): Promise<string> {
  let message = `请求失败（${response.status}）`
  try {
    const body = (await response.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') {
      message = body.detail
    }
  } catch {
    // 响应不是 JSON 时保留默认提示
  }
  return message
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json' },
  })

  if (!response.ok) {
    throw new ApiError(response.status, await parseErrorMessage(response))
  }

  if (response.status === 204) {
    return undefined as T
  }
  return response.json() as Promise<T>
}

export function listScales(): Promise<ScaleSummary[]> {
  return request<ScaleSummary[]>('/scales')
}

export function getScale(scaleId: string): Promise<ScaleDetail> {
  return request<ScaleDetail>(`/scales/${scaleId}`)
}

export function createAssessment(
  scaleId: string,
  answers: Record<string, number>,
): Promise<AssessmentReport> {
  return request<AssessmentReport>('/assessments', {
    method: 'POST',
    body: JSON.stringify({ scale_id: scaleId, answers }),
  })
}

export function listAssessments(limit = 20, offset = 0): Promise<AssessmentList> {
  return request<AssessmentList>(`/assessments?limit=${limit}&offset=${offset}`)
}

export function getAssessment(assessmentId: number): Promise<AssessmentReport> {
  return request<AssessmentReport>(`/assessments/${assessmentId}`)
}

export function sendChat(
  question: string,
  history: ChatMessage[],
  sessionId?: string | null,
): Promise<ChatResponse> {
  return request<ChatResponse>('/chat', {
    method: 'POST',
    body: JSON.stringify({ question, history, session_id: sessionId ?? null }),
  })
}

export interface StreamChatHandlers {
  onMeta?: (meta: ChatStreamMeta) => void
  onDelta?: (delta: ChatStreamDelta) => void
  onDone?: (done: ChatStreamDone) => void
  onError?: (err: ChatStreamError) => void
}

export async function streamChat(
  params: {
    question: string
    history: ChatMessage[]
    sessionId?: string | null
  },
  handlers: StreamChatHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify({
      question: params.question,
      history: params.history,
      session_id: params.sessionId ?? null,
    }),
    signal,
  })

  if (!response.ok) {
    throw new ApiError(response.status, await parseErrorMessage(response))
  }

  if (!response.body) {
    throw new Error('浏览器不支持流式响应读取')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const dispatch = (event: string, rawData: string) => {
    let parsed: unknown
    try {
      parsed = JSON.parse(rawData)
    } catch {
      return
    }
    if (event === 'meta') {
      handlers.onMeta?.(parsed as ChatStreamMeta)
    } else if (event === 'delta') {
      handlers.onDelta?.(parsed as ChatStreamDelta)
    } else if (event === 'done') {
      handlers.onDone?.(parsed as ChatStreamDone)
    } else if (event === 'error') {
      handlers.onError?.(parsed as ChatStreamError)
    }
  }

  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) {
        break
      }
      buffer += decoder.decode(value, { stream: true })
      const { events, remainder } = extractSseEvents(buffer)
      buffer = remainder
      for (const item of events) {
        dispatch(item.event, item.data)
      }
    }

    buffer += decoder.decode()
    if (buffer.trim()) {
      const { events } = extractSseEvents(`${buffer}\n\n`)
      for (const item of events) {
        dispatch(item.event, item.data)
      }
    }
  } finally {
    reader.releaseLock()
  }
}

export function listChatSessions(limit = 50, offset = 0): Promise<ChatSessionList> {
  return request<ChatSessionList>(`/chat/sessions?limit=${limit}&offset=${offset}`)
}

export function createChatSession(title?: string): Promise<ChatSession> {
  return request<ChatSession>('/chat/sessions', {
    method: 'POST',
    body: JSON.stringify(title ? { title } : {}),
  })
}

export function getChatSession(sessionId: string): Promise<ChatSessionDetail> {
  return request<ChatSessionDetail>(`/chat/sessions/${sessionId}`)
}

export function renameChatSession(sessionId: string, title: string): Promise<ChatSession> {
  return request<ChatSession>(`/chat/sessions/${sessionId}`, {
    method: 'PATCH',
    body: JSON.stringify({ title }),
  })
}

export function deleteChatSession(sessionId: string): Promise<void> {
  return request<void>(`/chat/sessions/${sessionId}`, { method: 'DELETE' })
}

export function interpretAssessment(assessmentId: number): Promise<InterpretResponse> {
  return request<InterpretResponse>(`/assessments/${assessmentId}/interpret`, {
    method: 'POST',
  })
}

export function getLlmSettings(): Promise<LLMSettings> {
  return request<LLMSettings>('/settings/llm')
}

export function updateLlmSettings(payload: LLMSettingsUpdate): Promise<LLMSettings> {
  return request<LLMSettings>('/settings/llm', {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export function testLlmConnection(payload?: LLMTestRequest): Promise<LLMTestResult> {
  return request<LLMTestResult>('/settings/llm/test', {
    method: 'POST',
    body: JSON.stringify(payload ?? {}),
  })
}

export function listLlmUsage(): Promise<UsageList> {
  return request<UsageList>('/settings/llm/usage')
}

export function listExploreScales(): Promise<ExploreScaleSummary[]> {
  return request<ExploreScaleSummary[]>('/explore/scales')
}

export function getExploreScale(kind: string): Promise<ExploreScaleDetail> {
  return request<ExploreScaleDetail>(`/explore/scales/${kind}`)
}

export function createExploreAssessment(
  kind: string,
  answers: Record<string, number>,
): Promise<ExploreAssessment> {
  return request<ExploreAssessment>('/explore/assessments', {
    method: 'POST',
    body: JSON.stringify({ kind, answers }),
  })
}

export function listExploreAssessments(
  kind?: string,
  limit = 20,
  offset = 0,
): Promise<ExploreAssessmentList> {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (kind) {
    params.set('kind', kind)
  }
  return request<ExploreAssessmentList>(`/explore/assessments?${params.toString()}`)
}

export function getExploreAssessment(assessmentId: number): Promise<ExploreAssessment> {
  return request<ExploreAssessment>(`/explore/assessments/${assessmentId}`)
}

export function listExplorePrompts(): Promise<ExplorePrompt[]> {
  return request<ExplorePrompt[]>('/explore/prompts')
}

export function createExploreReflection(payload: {
  prompt_id: string
  text: string
  assessment_id?: number | null
}): Promise<ExploreReflection> {
  return request<ExploreReflection>('/explore/reflections', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function listExploreReflections(limit = 20, offset = 0): Promise<ExploreReflectionList> {
  return request<ExploreReflectionList>(`/explore/reflections?limit=${limit}&offset=${offset}`)
}

export function deleteExploreReflection(reflectionId: number): Promise<void> {
  return request<void>(`/explore/reflections/${reflectionId}`, { method: 'DELETE' })
}

export function listWikiArticles(tag?: string): Promise<WikiArticleList> {
  const query = tag ? `?tag=${encodeURIComponent(tag)}` : ''
  return request<WikiArticleList>(`/knowledge/articles${query}`)
}

export function getWikiArticle(slug: string): Promise<WikiArticleDetail> {
  return request<WikiArticleDetail>(`/knowledge/articles/${encodeURIComponent(slug)}`)
}

export function searchKnowledge(q: string, k = 5): Promise<KnowledgeSearchResult> {
  const params = new URLSearchParams({ q, k: String(k) })
  return request<KnowledgeSearchResult>(`/knowledge/search?${params.toString()}`)
}

export function getTrend(scaleId: string, limit = 30): Promise<TrendResponse> {
  const params = new URLSearchParams({ scale_id: scaleId, limit: String(limit) })
  return request<TrendResponse>(`/insights/trend?${params.toString()}`)
}

export function generateTrendAiAnalysis(
  scaleId: string,
  limit = 30,
): Promise<TrendAiAnalysis> {
  return request<TrendAiAnalysis>('/insights/trend/ai-analysis', {
    method: 'POST',
    body: JSON.stringify({ scale_id: scaleId, limit }),
  })
}

export function exportAllData(): Promise<Record<string, unknown>> {
  return request<Record<string, unknown>>('/data/export')
}

export function clearAllData(): Promise<DataClearResult> {
  return request<DataClearResult>('/data', { method: 'DELETE' })
}
