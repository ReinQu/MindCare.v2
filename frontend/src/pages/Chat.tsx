import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  ApiError,
  createChatSession,
  deleteChatSession,
  getChatSession,
  sendChat,
} from '../api'
import CitationList from '../components/CitationList'
import CrisisAlert from '../components/CrisisAlert'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import type {
  ChatMessage,
  ChatMessageRecord,
  Citation,
  CrisisResource,
} from '../types'

const MAX_HISTORY_MESSAGES = 12
const SESSION_STORAGE_KEY = 'mindcare.chat.session_id'

interface DisplayMessage {
  role: 'user' | 'assistant'
  content: string
  citations?: Citation[]
  crisis?: boolean
  grounded?: boolean
  resources?: CrisisResource[]
}

function toDisplayMessage(record: ChatMessageRecord): DisplayMessage {
  return {
    role: record.role,
    content: record.content,
    citations: record.citations,
    crisis: record.crisis,
    grounded: record.grounded ?? undefined,
    resources: record.resources,
  }
}

function Chat() {
  const { sessionId: routeSessionId } = useParams<{ sessionId?: string }>()
  const navigate = useNavigate()
  const initialSessionId = routeSessionId ?? localStorage.getItem(SESSION_STORAGE_KEY)

  const [messages, setMessages] = useState<DisplayMessage[]>([])
  const [draft, setDraft] = useState('')
  const [loading, setLoading] = useState(false)
  const [restoring, setRestoring] = useState(() => Boolean(initialSessionId))
  const [sessionId, setSessionId] = useState<string | null>(initialSessionId)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const targetId = routeSessionId ?? localStorage.getItem(SESSION_STORAGE_KEY)
    if (!targetId) {
      return
    }

    let cancelled = false
    getChatSession(targetId)
      .then((detail) => {
        if (cancelled) {
          return
        }
        setSessionId(detail.id)
        localStorage.setItem(SESSION_STORAGE_KEY, detail.id)
        setMessages(detail.messages.map(toDisplayMessage))
        setError(null)
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return
        }
        localStorage.removeItem(SESSION_STORAGE_KEY)
        setSessionId(null)
        setError(err instanceof Error ? err.message : '恢复对话失败')
      })
      .finally(() => {
        if (!cancelled) {
          setRestoring(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [routeSessionId])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const question = draft.trim()
    if (!question || loading || restoring) {
      return
    }

    const history: ChatMessage[] = messages
      .slice(-MAX_HISTORY_MESSAGES)
      .map(({ role, content }) => ({ role, content }))

    setError(null)
    setDraft('')
    setMessages((previous) => [...previous, { role: 'user', content: question }])
    setLoading(true)

    try {
      let activeSessionId = sessionId
      if (!activeSessionId) {
        const session = await createChatSession()
        activeSessionId = session.id
        setSessionId(activeSessionId)
        localStorage.setItem(SESSION_STORAGE_KEY, activeSessionId)
        navigate(`/chat/${activeSessionId}`, { replace: true })
      }

      const response = await sendChat(question, history, activeSessionId)
      setMessages((previous) => [
        ...previous,
        {
          role: 'assistant',
          content: response.answer,
          citations: response.citations,
          crisis: response.crisis,
          grounded: response.grounded,
          resources: response.resources,
        },
      ])
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 404) {
        localStorage.removeItem(SESSION_STORAGE_KEY)
        setSessionId(null)
      }
      setError(err instanceof Error ? err.message : '发送失败')
    } finally {
      setLoading(false)
    }
  }

  async function handleClear() {
    if (loading || restoring) {
      return
    }
    if (!window.confirm('清空当前对话？历史记录会从本机删除。')) {
      return
    }

    setError(null)
    try {
      if (sessionId) {
        await deleteChatSession(sessionId)
      }
    } catch (err: unknown) {
      if (!(err instanceof ApiError && err.status === 404)) {
        setError(err instanceof Error ? err.message : '清空对话失败')
        return
      }
    }

    localStorage.removeItem(SESSION_STORAGE_KEY)
    setSessionId(null)
    setMessages([])
    setDraft('')
    navigate('/chat', { replace: true })
  }

  const canClear = Boolean(sessionId) || messages.length > 0

  return (
    <section className="chat-layout">
      <PageHeader
        eyebrow="知识库问答"
        title="你可以问一个具体的困扰"
        description="回答只基于知识库资料，并给出来源；不提供诊断或药物建议。（M8+ 将升级为流式输出与多会话列表）"
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={handleClear}
            disabled={loading || restoring || !canClear}
          >
            清空对话
          </Button>
        }
      />

      <div className="chat-messages">
        {restoring && <p className="status-banner">正在恢复上次对话…</p>}

        {!restoring && messages.length === 0 && (
          <Card variant="alt">
            <p className="hint-text">
              比如：“晚上睡不着怎么办？”“怎么跟爸妈说我不想按他们的安排走？”
            </p>
          </Card>
        )}

        {messages.map((message, index) =>
          message.role === 'user' ? (
            <div className="chat-bubble chat-bubble--user" key={index}>
              {message.content}
            </div>
          ) : message.crisis ? (
            <CrisisAlert
              key={index}
              message={message.content}
              resources={message.resources ?? []}
            />
          ) : (
            <div className="chat-bubble chat-bubble--assistant" key={index}>
              {message.grounded === false && (
                <p className="chat-no-context">
                  这条回答没有检索到知识库依据，属于通用建议，仅供参考。
                </p>
              )}
              <p className="chat-answer">{message.content}</p>
              <CitationList citations={message.citations ?? []} />
            </div>
          ),
        )}

        {loading && <p className="status-banner">正在查资料并组织回答…</p>}
      </div>

      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}

      <form className="chat-form" onSubmit={handleSubmit}>
        <textarea
          className="chat-textarea"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder="说说你现在最困扰的事…"
          rows={3}
          maxLength={2000}
          disabled={loading || restoring}
        />
        <div className="chat-form-actions">
          <Button type="submit" disabled={loading || restoring || !draft.trim()}>
            {loading ? '发送中…' : '发送'}
          </Button>
        </div>
      </form>

      <p className="hint-text">
        本回答是自助参考，不构成医学诊断，也不能替代专业评估或治疗。
      </p>
    </section>
  )
}

export default Chat
