import type {
  AssessmentList,
  AssessmentReport,
  ChatMessage,
  ChatResponse,
  ChatSession,
  ChatSessionDetail,
  InterpretResponse,
  ScaleDetail,
  ScaleSummary,
} from './types'

const API_BASE = '/api'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json' },
  })

  if (!response.ok) {
    let message = `请求失败（${response.status}）`
    try {
      const body = (await response.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') {
        message = body.detail
      }
    } catch {
      // 响应不是 JSON 时保留默认提示
    }
    throw new ApiError(response.status, message)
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

export function createChatSession(): Promise<ChatSession> {
  return request<ChatSession>('/chat/sessions', {
    method: 'POST',
    body: JSON.stringify({}),
  })
}

export function getChatSession(sessionId: string): Promise<ChatSessionDetail> {
  return request<ChatSessionDetail>(`/chat/sessions/${sessionId}`)
}

export function deleteChatSession(sessionId: string): Promise<void> {
  return request<void>(`/chat/sessions/${sessionId}`, { method: 'DELETE' })
}

export function interpretAssessment(assessmentId: number): Promise<InterpretResponse> {
  return request<InterpretResponse>(`/assessments/${assessmentId}/interpret`, {
    method: 'POST',
  })
}
