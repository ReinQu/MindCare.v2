import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  createExploreReflection,
  deleteExploreReflection,
  getExploreAssessment,
  listExploreAssessments,
  listExplorePrompts,
  listExploreReflections,
} from '../api'
import CitationList from '../components/CitationList'
import CrisisAlert from '../components/CrisisAlert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import type { ExploreAssessment, ExplorePrompt, ExploreReflection } from '../types'

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })
}

function ReflectionCard({
  item,
  onDelete,
}: {
  item: ExploreReflection
  onDelete: (id: number) => void
}) {
  const { structured_output: out } = item

  return (
    <Card className="explore-reflection-card">
      <div className="report-section-head">
        <div>
          <Badge tone={item.crisis ? 'danger' : 'accent'}>{item.prompt_title}</Badge>
          {!item.crisis && !item.llm_used && (
            <Badge tone="neutral" className="explore-ml-2">
              离线安全引导模板
            </Badge>
          )}
        </div>
        <div className="explore-reflection-meta">
          <span className="hint-text">{formatDate(item.created_at)}</span>
          <Button variant="ghost" size="sm" onClick={() => onDelete(item.id)}>
            删除
          </Button>
        </div>
      </div>

      <blockquote className="explore-user-quote">{item.text}</blockquote>

      {item.crisis ? (
        <CrisisAlert message={out.empathy_ack} resources={item.resources} />
      ) : (
        <div className="explore-structured-grid">
          <div className="explore-block">
            <h4>感受确认</h4>
            <p>{out.empathy_ack}</p>
          </div>

          <div className="explore-block">
            <h4>温和观察</h4>
            <ul className="report-list">
              {out.observations.map((obs, idx) => (
                <li key={idx}>{obs}</li>
              ))}
            </ul>
          </div>

          <div className="explore-block">
            <h4>一个最小实验</h4>
            <p>{out.micro_experiment}</p>
          </div>

          <div className="explore-block">
            <h4>留给你的开放问题</h4>
            <p>{out.open_question}</p>
          </div>

          {out.support_note && <p className="hint-text">{out.support_note}</p>}
          <CitationList citations={item.citations} />
        </div>
      )}
    </Card>
  )
}

function ExploreReflect() {
  const [searchParams] = useSearchParams()
  const linkedParam = searchParams.get('assessmentId')

  const [prompts, setPrompts] = useState<ExplorePrompt[]>([])
  const [selectedPromptId, setSelectedPromptId] = useState('trigger')
  const [linkedAssessment, setLinkedAssessment] = useState<ExploreAssessment | null>(null)
  const [includeAssessment, setIncludeAssessment] = useState(true)

  const [text, setText] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)

  const [reflections, setReflections] = useState<ExploreReflection[]>([])
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    const assessmentPromise = linkedParam
      ? getExploreAssessment(Number(linkedParam)).catch(() => null)
      : listExploreAssessments(undefined, 1, 0)
          .then((res) => res.items[0] ?? null)
          .catch(() => null)

    Promise.all([
      listExplorePrompts(),
      listExploreReflections(20, 0),
      assessmentPromise,
    ])
      .then(([promptList, history, latestAssessment]) => {
        if (cancelled) {
          return
        }
        setPrompts(promptList)
        if (promptList.length > 0) {
          setSelectedPromptId(promptList[0].id)
        }
        setReflections(history.items)
        setLinkedAssessment(latestAssessment)
        setLoadError(null)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setLoadError(err instanceof Error ? err.message : '加载反思页失败')
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [linkedParam])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const cleaned = text.trim()
    if (!cleaned || submitting) {
      return
    }
    setSubmitting(true)
    setSubmitError(null)
    try {
      const created = await createExploreReflection({
        prompt_id: selectedPromptId,
        text: cleaned,
        assessment_id:
          includeAssessment && linkedAssessment ? linkedAssessment.id : null,
      })
      setReflections((prev) => [created, ...prev])
      setText('')
    } catch (err: unknown) {
      setSubmitError(err instanceof Error ? err.message : '提交反思失败')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleDelete(id: number) {
    try {
      await deleteExploreReflection(id)
      setReflections((prev) => prev.filter((item) => item.id !== id))
    } catch (err: unknown) {
      setSubmitError(err instanceof Error ? err.message : '删除失败')
    }
  }

  const activePrompt = prompts.find((item) => item.id === selectedPromptId)

  return (
    <section className="page-stack reading-width">
      <PageHeader
        eyebrow="引导式自由书写"
        title="写下此刻的反应与保护方式"
        description="先选一张引导卡，把真实的感受和经过写下来。系统会先做危机检测，再按安全护栏生成温和的结构化反思。"
        actions={
          <Link className="mc-btn mc-btn--ghost mc-btn--sm" to="/explore">
            返回探索
          </Link>
        }
      />

      <div className="explore-notice" role="note">
        <Badge tone="warm">隐私与边界提示</Badge>
        <span>
          自由书写正文会发送给你在「设置」中选择的模型服务商（Mock 模式不出本机）。本反思不构成心理咨询或诊断，尚未经过专业人员审校。
        </span>
      </div>

      {loading && <p className="status-banner">正在加载引导卡与历史记录…</p>}

      {!loading && loadError && (
        <div className="status-banner status-banner--error" role="alert">
          <p>{loadError}</p>
        </div>
      )}

      {!loading && !loadError && (
        <>
          <div className="prompt-card-grid" role="radiogroup" aria-label="选择引导卡">
            {prompts.map((card) => {
              const active = card.id === selectedPromptId
              return (
                <button
                  key={card.id}
                  type="button"
                  role="radio"
                  aria-checked={active}
                  className={`prompt-card ${active ? 'is-active' : ''}`.trim()}
                  onClick={() => setSelectedPromptId(card.id)}
                >
                  <strong>{card.title}</strong>
                  <span>{card.subtitle}</span>
                </button>
              )
            })}
          </div>

          <Card>
            <form className="settings-form" onSubmit={handleSubmit}>
              {linkedAssessment && (
                <label className="explore-checkbox">
                  <input
                    type="checkbox"
                    checked={includeAssessment}
                    onChange={(event) => setIncludeAssessment(event.target.checked)}
                  />
                  <span>
                    附带自查维度摘要作为参考（{linkedAssessment.scale_name}：
                    {linkedAssessment.summary_label}）
                  </span>
                </label>
              )}

              <div className="field-group">
                <label htmlFor="reflect-textarea">
                  {activePrompt?.title ?? '写下你的想法'}
                </label>
                <textarea
                  id="reflect-textarea"
                  className="chat-textarea"
                  rows={5}
                  maxLength={2000}
                  value={text}
                  onChange={(event) => setText(event.target.value)}
                  placeholder={activePrompt?.placeholder ?? '写下你的真实感受…'}
                  disabled={submitting}
                />
                <span className="hint-text">{text.length} / 2000 字</span>
              </div>

              {submitError && (
                <p className="form-error" role="alert">
                  {submitError}
                </p>
              )}

              <div className="chat-form-actions">
                <Button type="submit" disabled={submitting || !text.trim()}>
                  {submitting ? '正在校验并生成反思…' : '提交并获取反思'}
                </Button>
              </div>
            </form>
          </Card>

          <div className="page-stack">
            <h2>反思记录（{reflections.length}）</h2>
            {reflections.length === 0 ? (
              <p className="hint-text">还没有反思记录，挑一张引导卡写几句话开始吧。</p>
            ) : (
              reflections.map((item) => (
                <ReflectionCard
                  key={item.id}
                  item={item}
                  onDelete={(id) => void handleDelete(id)}
                />
              ))
            )}
          </div>
        </>
      )}
    </section>
  )
}

export default ExploreReflect
