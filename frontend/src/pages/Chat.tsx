import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import {
  ApiError,
  createChatSession,
  deleteChatSession,
  getChatSession,
  getLlmSettings,
  listChatSessions,
  renameChatSession,
  streamChat,
} from '../api'
import CitationList from '../components/CitationList'
import CrisisAlert from '../components/CrisisAlert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import type {
  ChatMessage,
  ChatMessageRecord,
  ChatSession,
  Citation,
  CrisisResource,
  LLMSettings,
} from '../types'

const MAX_HISTORY_MESSAGES = 12
const SESSION_STORAGE_KEY = 'mindcare.chat.session_id'

interface DisplayMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: Citation[]
  crisis?: boolean
  grounded?: boolean
  resources?: CrisisResource[]
  streaming?: boolean
  aborted?: boolean
  persisted?: boolean
}

function makeMessageId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

function toDisplayMessage(record: ChatMessageRecord): DisplayMessage {
  return {
    id: `db-${record.id}`,
    role: record.role,
    content: record.content,
    citations: record.citations,
    crisis: record.crisis,
    grounded: record.grounded ?? undefined,
    resources: record.resources,
    persisted: true,
  }
}

function formatSessionTitle(session: ChatSession): string {
  return session.title?.trim() || '新对话'
}

function stripInlineCitationMarkers(text: string): string {
  return text.replace(/\[\d+\]/g, '')
}

function Chat() {
  const { sessionId: routeSessionId } = useParams<{ sessionId?: string }>()
  const navigate = useNavigate()

  const [sessions, setSessions] = useState<ChatSession[]>([])
  const [sessionsLoading, setSessionsLoading] = useState(true)
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const [messages, setMessages] = useState<DisplayMessage[]>([])
  const [draft, setDraft] = useState('')
  const [streaming, setStreaming] = useState(false)
  const [restoring, setRestoring] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [retryQuestion, setRetryQuestion] = useState<string | null>(null)

  const [llmSettings, setLlmSettings] = useState<LLMSettings | null>(null)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingTitle, setEditingTitle] = useState('')

  const abortRef = useRef<AbortController | null>(null)
  // 刚新建并导航到 /chat/:id 时跳过一次回拉，避免冲掉正在流式渲染的气泡。
  const skipNextLoadIdRef = useRef<string | null>(null)

  const refreshSessions = useCallback(async () => {
    try {
      const result = await listChatSessions(50, 0)
      setSessions(result.items)
    } catch {
      // 侧栏列表加载失败时不阻塞主对话
    } finally {
      setSessionsLoading(false)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    listChatSessions(50, 0)
      .then((result) => {
        if (!cancelled) {
          setSessions(result.items)
        }
      })
      .catch(() => {
        // 侧栏列表加载失败时不阻塞主对话
      })
      .finally(() => {
        if (!cancelled) {
          setSessionsLoading(false)
        }
      })

    getLlmSettings()
      .then((data) => {
        if (!cancelled) {
          setLlmSettings(data)
        }
      })
      .catch(() => {
        // 模型设置读取失败时降级不显示徽章
      })

    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    return () => {
      abortRef.current?.abort()
    }
  }, [])

  useEffect(() => {
    if (!routeSessionId) {
      return
    }
    if (skipNextLoadIdRef.current === routeSessionId) {
      skipNextLoadIdRef.current = null
      return
    }

    let cancelled = false
    Promise.resolve().then(() => {
      if (!cancelled) {
        setRestoring(true)
        setError(null)
        setRetryQuestion(null)
      }
    })

    getChatSession(routeSessionId)
      .then((detail) => {
        if (cancelled) {
          return
        }
        localStorage.setItem(SESSION_STORAGE_KEY, detail.id)
        setMessages(detail.messages.map(toDisplayMessage))
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return
        }
        if (err instanceof ApiError && err.status === 404) {
          localStorage.removeItem(SESSION_STORAGE_KEY)
          navigate('/chat', { replace: true })
        }
        setMessages([])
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
  }, [routeSessionId, navigate])

  function stopStreaming() {
    abortRef.current?.abort()
  }

  function handleNewSession() {
    stopStreaming()
    localStorage.removeItem(SESSION_STORAGE_KEY)
    setMessages([])
    setDraft('')
    setError(null)
    setRetryQuestion(null)
    setSidebarOpen(false)
    navigate('/chat')
  }

  function handleSelectSession(targetId: string) {
    if (targetId === routeSessionId) {
      setSidebarOpen(false)
      return
    }
    stopStreaming()
    setEditingId(null)
    setSidebarOpen(false)
    navigate(`/chat/${targetId}`)
  }

  function startRename(session: ChatSession) {
    setEditingId(session.id)
    setEditingTitle(formatSessionTitle(session))
  }

  async function submitRename(sessionId: string) {
    const trimmed = editingTitle.trim()
    if (!trimmed) {
      return
    }
    try {
      const updated = await renameChatSession(sessionId, trimmed)
      setSessions((prev) => prev.map((item) => (item.id === sessionId ? updated : item)))
      setEditingId(null)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '重命名失败')
    }
  }

  async function handleDeleteSession(targetId: string) {
    if (!window.confirm('删除这个对话？相关消息会从本机移除。')) {
      return
    }
    if (targetId === routeSessionId) {
      stopStreaming()
    }
    try {
      await deleteChatSession(targetId)
    } catch (err: unknown) {
      if (!(err instanceof ApiError && err.status === 404)) {
        setError(err instanceof Error ? err.message : '删除对话失败')
        return
      }
    }

    setSessions((prev) => prev.filter((item) => item.id !== targetId))
    if (targetId === routeSessionId) {
      localStorage.removeItem(SESSION_STORAGE_KEY)
      setMessages([])
      setError(null)
      setRetryQuestion(null)
      navigate('/chat', { replace: true })
    }
  }

  async function runStreamQuestion(question: string) {
    if (!question || streaming || restoring) {
      return
    }

    const history: ChatMessage[] = messages
      .filter((msg) => !msg.streaming && msg.content.trim().length > 0)
      .slice(-MAX_HISTORY_MESSAGES)
      .map(({ role, content }) => ({ role, content }))

    const userMsgId = makeMessageId('user')
    const assistantMsgId = makeMessageId('assistant')

    setError(null)
    setRetryQuestion(null)
    setDraft('')
    setStreaming(true)
    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: 'user', content: question },
      { id: assistantMsgId, role: 'assistant', content: '', streaming: true },
    ])

    const updateAssistant = (updater: (msg: DisplayMessage) => DisplayMessage) => {
      setMessages((prev) =>
        prev.map((item) => (item.id === assistantMsgId ? updater(item) : item)),
      )
    }

    const controller = new AbortController()
    abortRef.current = controller

    try {
      let activeSessionId = routeSessionId ?? null
      if (!activeSessionId) {
        const created = await createChatSession()
        activeSessionId = created.id
        skipNextLoadIdRef.current = activeSessionId
        localStorage.setItem(SESSION_STORAGE_KEY, activeSessionId)
        setSessions((prev) => [created, ...prev])
        navigate(`/chat/${activeSessionId}`, { replace: true })
      }

      let receivedTerminal = false
      await streamChat(
        { question, history, sessionId: activeSessionId },
        {
          onMeta: (meta) => {
            updateAssistant((msg) => ({
              ...msg,
              citations: meta.citations,
              grounded: meta.grounded,
              crisis: meta.crisis,
              resources: meta.resources,
            }))
          },
          onDelta: (delta) => {
            updateAssistant((msg) => ({
              ...msg,
              content: msg.content + delta.text,
            }))
          },
          onDone: (done) => {
            receivedTerminal = true
            updateAssistant((msg) => ({
              ...msg,
              content: done.answer,
              citations: done.citations,
              grounded: done.grounded,
              crisis: done.crisis,
              resources: done.resources,
              streaming: false,
              persisted: done.persisted,
            }))
            void refreshSessions()
          },
          onError: (streamErr) => {
            receivedTerminal = true
            updateAssistant((msg) => ({
              ...msg,
              streaming: false,
            }))
            setError(streamErr.message || '模型输出中断')
            setRetryQuestion(question)
          },
        },
        controller.signal,
      )

      if (!receivedTerminal) {
        updateAssistant((msg) => ({ ...msg, streaming: false }))
      }
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        updateAssistant((msg) => ({
          ...msg,
          streaming: false,
          aborted: true,
        }))
        return
      }

      updateAssistant((msg) => ({ ...msg, streaming: false }))
      // 若尚未收到任何文字，移除空白占位气泡，保持界面干净
      setMessages((prev) =>
        prev.filter((item) => item.id !== assistantMsgId || item.content.trim().length > 0),
      )

      if (err instanceof ApiError && err.status === 404) {
        localStorage.removeItem(SESSION_STORAGE_KEY)
        navigate('/chat', { replace: true })
      }
      setError(err instanceof Error ? err.message : '发送失败')
      setRetryQuestion(question)
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null
      }
      setStreaming(false)
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    void runStreamQuestion(draft.trim())
  }

  const activeProviderSpec = llmSettings?.providers.find(
    (item) => item.id === llmSettings.provider,
  )
  const missingKeyWarning = Boolean(
    llmSettings && activeProviderSpec?.requires_key && !llmSettings.has_api_key,
  )

  return (
    <section className="page-stack">
      <PageHeader
        eyebrow="知识库流式问答"
        title="你可以问一个具体的困扰"
        description="回答优先基于知识库资料并给出来源；危机信号即时拦截，不提供诊断或药物建议。"
        actions={
          <div className="chat-header-actions">
            <Button
              variant="secondary"
              size="sm"
              className="chat-sidebar-toggle"
              onClick={() => setSidebarOpen((open) => !open)}
              aria-expanded={sidebarOpen}
            >
              会话列表（{sessions.length}）
            </Button>
            {llmSettings && (
              <Link
                to="/settings"
                className="mc-badge mc-badge--accent chat-model-badge"
                title="点击前往模型设置"
              >
                {activeProviderSpec?.label ?? llmSettings.provider} · {llmSettings.model}
              </Link>
            )}
          </div>
        }
      />

      {missingKeyWarning && (
        <div className="chat-key-banner" role="status">
          <span>
            当前服务商（{activeProviderSpec?.label}）尚未配置 API Key，发送消息将会失败。
          </span>
          <Link className="mc-btn mc-btn--secondary mc-btn--sm" to="/settings">
            去设置或切换 Mock
          </Link>
        </div>
      )}

      <div className="chat-workspace">
        <aside
          className={`mc-card chat-sidebar ${sidebarOpen ? 'is-open' : ''}`.trim()}
          aria-label="历史会话列表"
        >
          <div className="chat-sidebar-head">
            <h2 className="chat-sidebar-title">对话列表</h2>
            <Button variant="primary" size="sm" onClick={handleNewSession}>
              + 新建对话
            </Button>
          </div>

          {sessionsLoading ? (
            <p className="hint-text">正在加载会话…</p>
          ) : sessions.length === 0 ? (
            <p className="hint-text">暂无历史对话，发一条消息会自动创建。</p>
          ) : (
            <ul className="chat-session-list">
              {sessions.map((session) => {
                const isActive = session.id === routeSessionId
                const isEditing = editingId === session.id
                return (
                  <li
                    key={session.id}
                    className={`chat-session-item ${isActive ? 'is-active' : ''}`.trim()}
                  >
                    {isEditing ? (
                      <form
                        className="chat-rename-form"
                        onSubmit={(e) => {
                          e.preventDefault()
                          void submitRename(session.id)
                        }}
                      >
                        <input
                          type="text"
                          className="chat-rename-input"
                          value={editingTitle}
                          onChange={(e) => setEditingTitle(e.target.value)}
                          maxLength={80}
                          aria-label="会话标题"
                          autoFocus
                        />
                        <div className="chat-session-ops">
                          <Button type="submit" variant="primary" size="sm">
                            保存
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setEditingId(null)}
                          >
                            取消
                          </Button>
                        </div>
                      </form>
                    ) : (
                      <>
                        <button
                          type="button"
                          className="chat-session-select"
                          onClick={() => handleSelectSession(session.id)}
                          aria-current={isActive ? 'page' : undefined}
                        >
                          <span className="chat-session-name">
                            {formatSessionTitle(session)}
                          </span>
                          <span className="chat-session-count">
                            {session.message_count} 条消息
                          </span>
                        </button>
                        <div className="chat-session-ops">
                          <button
                            type="button"
                            className="chat-icon-btn"
                            onClick={() => startRename(session)}
                          >
                            重命名
                          </button>
                          <button
                            type="button"
                            className="chat-icon-btn chat-icon-btn--danger"
                            onClick={() => void handleDeleteSession(session.id)}
                          >
                            删除
                          </button>
                        </div>
                      </>
                    )}
                  </li>
                )
              })}
            </ul>
          )}
        </aside>

        <div className="chat-main">
          <div
            className="chat-messages"
            aria-live="polite"
            aria-busy={streaming || restoring}
          >
            {restoring && <p className="status-banner">正在恢复对话记录…</p>}

            {!restoring && messages.length === 0 && (
              <Card variant="alt">
                <p className="hint-text">
                  你可以这样开始：“晚上睡不着怎么办？”、“一到ddl就拖延怎么拆第一步？”
                </p>
              </Card>
            )}

            {messages.map((message) =>
              message.role === 'user' ? (
                <div className="chat-bubble chat-bubble--user" key={message.id}>
                  {message.content}
                </div>
              ) : message.crisis ? (
                <CrisisAlert
                  key={message.id}
                  message={message.content}
                  resources={message.resources ?? []}
                />
              ) : (
                <div className="chat-bubble chat-bubble--assistant" key={message.id}>
                  {message.grounded === false && (
                    <p className="chat-no-context">
                      这条回答没有检索到知识库依据，属于通用建议，仅供参考。
                    </p>
                  )}
                  <p className="chat-answer">
                    {stripInlineCitationMarkers(message.content) ||
                      (message.streaming ? '正在组织回答…' : '')}
                    {message.streaming && (
                      <span className="chat-cursor" aria-hidden="true" />
                    )}
                  </p>
                  {message.aborted && (
                    <Badge tone="neutral">已停止生成，本轮未保存到历史</Badge>
                  )}
                  {message.persisted === false && !message.aborted && !message.streaming && (
                    <Badge tone="warm">回答已生成，但本轮未能写入本地记录</Badge>
                  )}
                  <CitationList citations={message.citations ?? []} />
                </div>
              ),
            )}

            {messages.some((m) => m.role === 'assistant' && !m.crisis) && (
              <p className="chat-answer-footnote">
                本回答是自助参考，不构成医学诊断，也不能替代专业评估或治疗。
              </p>
            )}
          </div>

          {error && (
            <div className="status-banner status-banner--error" role="alert">
              <p>{error}</p>
              {retryQuestion && (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void runStreamQuestion(retryQuestion)}
                >
                  重试刚才的问题
                </Button>
              )}
            </div>
          )}

          <form className="chat-form" onSubmit={handleSubmit}>
            <textarea
              className="chat-textarea"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder={
                messages.length > 0 ? '继续你的想法...' : '说说你现在最困扰的事…'
              }
              rows={3}
              maxLength={2000}
              disabled={streaming || restoring}
            />
            <div className="chat-form-actions">
              {streaming ? (
                <Button variant="danger" onClick={stopStreaming}>
                  停止生成
                </Button>
              ) : (
                <Button type="submit" disabled={restoring || !draft.trim()}>
                  发送
                </Button>
              )}
            </div>
          </form>
        </div>
      </div>
    </section>
  )
}

export default Chat
