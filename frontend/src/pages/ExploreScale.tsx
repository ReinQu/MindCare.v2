import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { createExploreAssessment, getExploreScale } from '../api'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { PageHeader } from '../components/ui/PageHeader'
import type { ExploreScaleDetail } from '../types'

function ExploreScaleInner({ kind }: { kind: string }) {
  const navigate = useNavigate()
  const [scale, setScale] = useState<ExploreScaleDetail | null>(null)
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    getExploreScale(kind)
      .then((data) => {
        if (!cancelled) {
          setScale(data)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '加载探索量表失败')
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
  }, [kind])

  const total = scale?.questions.length ?? 0
  const answered = scale
    ? scale.questions.filter((q) => answers[q.id] !== undefined).length
    : 0
  const remaining = total - answered
  const progress = total === 0 ? 0 : Math.round((answered / total) * 100)

  async function handleSubmit() {
    if (!scale || remaining > 0 || submitting) {
      return
    }
    setSubmitting(true)
    setSubmitError(null)
    try {
      const created = await createExploreAssessment(scale.kind, answers)
      navigate(`/explore/result/${created.id}`)
    } catch (err: unknown) {
      setSubmitError(err instanceof Error ? err.message : '提交失败')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return <p className="status-banner">正在加载自查题目…</p>
  }

  if (error || !scale) {
    return (
      <div className="status-banner status-banner--error" role="alert">
        <p>{error ?? '未找到该探索量表'}</p>
        <Link className="mc-btn mc-btn--secondary mc-btn--sm" to="/explore">
          返回探索首页
        </Link>
      </div>
    )
  }

  return (
    <section className="questionnaire">
      <PageHeader
        eyebrow="自我探索自查"
        title={scale.name}
        description={scale.description}
        actions={
          <Link className="mc-btn mc-btn--ghost mc-btn--sm" to="/explore">
            返回探索
          </Link>
        }
      />

      <div className="explore-notice" role="note">
        <Badge tone="warm">非诊断</Badge>
        <span>{scale.unreviewed_notice}</span>
      </div>

      <div
        className="progress-track"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={answered}
      >
        <div className="progress-fill" style={{ width: `${progress}%` }} />
      </div>
      <p className="progress-text">
        已答 {answered} / {total}
      </p>

      <form
        onSubmit={(event) => {
          event.preventDefault()
          void handleSubmit()
        }}
      >
        {scale.questions.map((question, index) => (
          <fieldset className="question-card" key={question.id}>
            <legend>
              <span className="question-index">{index + 1}.</span> {question.text}
            </legend>
            <div className="question-options">
              {scale.options.map((option, idx) => {
                const score = idx + 1
                return (
                  <label className="question-option" key={score}>
                    <input
                      type="radio"
                      name={question.id}
                      value={score}
                      checked={answers[question.id] === score}
                      onChange={() =>
                        setAnswers((prev) => ({ ...prev, [question.id]: score }))
                      }
                    />
                    <span>{option}</span>
                  </label>
                )
              })}
            </div>
          </fieldset>
        ))}

        {submitError && (
          <p className="form-error" role="alert">
            提交失败：{submitError}
          </p>
        )}

        <div className="questionnaire-actions">
          <Link className="mc-btn mc-btn--secondary" to="/explore">
            返回
          </Link>
          <Button type="submit" disabled={remaining > 0 || submitting}>
            {submitting
              ? '生成结果中…'
              : remaining > 0
                ? `还有 ${remaining} 题未答`
                : '查看维度结果'}
          </Button>
        </div>
      </form>

      <p className="hint-text">{scale.disclaimer}</p>
    </section>
  )
}

function ExploreScale() {
  const { kind = '' } = useParams<{ kind: string }>()
  return <ExploreScaleInner key={kind} kind={kind} />
}

export default ExploreScale
