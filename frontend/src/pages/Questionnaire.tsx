import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { createAssessment, getScale } from '../api'
import { Button } from '../components/ui/Button'
import { PageHeader } from '../components/ui/PageHeader'
import type { ScaleDetail } from '../types'

function QuestionnaireInner({ scaleId }: { scaleId: string }) {
  const navigate = useNavigate()
  const [scale, setScale] = useState<ScaleDetail | null>(null)
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    getScale(scaleId)
      .then((data) => {
        if (!cancelled) {
          setScale(data)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '加载失败')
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
  }, [scaleId])

  const total = scale?.questions.length ?? 0
  const answered = scale
    ? scale.questions.filter((question) => answers[question.id] !== undefined).length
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
      const result = await createAssessment(scale.id, answers)
      navigate(`/report/${result.id}`)
    } catch (err: unknown) {
      setSubmitError(err instanceof Error ? err.message : '提交失败')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return <p className="status-banner">正在加载题目…</p>
  }

  if (error || !scale) {
    return (
      <div className="status-banner status-banner--error" role="alert">
        <p>题目加载失败：{error ?? '量表不存在'}</p>
        <Link className="mc-btn mc-btn--secondary mc-btn--sm" to="/">
          返回首页
        </Link>
      </div>
    )
  }

  return (
    <section className="questionnaire">
      <PageHeader
        eyebrow="问卷测评"
        title={scale.name}
        description={scale.description}
        actions={
          <Link className="mc-btn mc-btn--ghost mc-btn--sm" to="/">
            返回首页
          </Link>
        }
      />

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
              {question.options.map((option, optionIndex) => (
                <label className="question-option" key={optionIndex}>
                  <input
                    type="radio"
                    name={question.id}
                    value={optionIndex}
                    checked={answers[question.id] === optionIndex}
                    onChange={() =>
                      setAnswers((previous) => ({
                        ...previous,
                        [question.id]: optionIndex,
                      }))
                    }
                  />
                  <span>{option}</span>
                </label>
              ))}
            </div>
          </fieldset>
        ))}

        {submitError && (
          <p className="form-error" role="alert">
            提交失败：{submitError}
          </p>
        )}

        <div className="questionnaire-actions">
          <Link className="mc-btn mc-btn--secondary" to="/">
            返回
          </Link>
          <Button type="submit" disabled={remaining > 0 || submitting}>
            {submitting
              ? '提交中…'
              : remaining > 0
                ? `还有 ${remaining} 题未答`
                : '提交并查看报告'}
          </Button>
        </div>
      </form>
    </section>
  )
}

function Questionnaire() {
  const { scaleId = '' } = useParams<{ scaleId: string }>()
  return <QuestionnaireInner key={scaleId} scaleId={scaleId} />
}

export default Questionnaire
