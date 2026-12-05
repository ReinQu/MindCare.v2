import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getAssessment, interpretAssessment } from '../api'
import CitationList from '../components/CitationList'
import CrisisAlert from '../components/CrisisAlert'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import type { AssessmentReport, InterpretResponse } from '../types'

function ReportInner({ assessmentId }: { assessmentId: string }) {
  const [assessment, setAssessment] = useState<AssessmentReport | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [interpretation, setInterpretation] = useState<InterpretResponse | null>(null)
  const [interpretLoading, setInterpretLoading] = useState(false)
  const [interpretError, setInterpretError] = useState<string | null>(null)

  useEffect(() => {
    const parsedId = Number(assessmentId)
    let cancelled = false

    if (!Number.isInteger(parsedId) || parsedId <= 0) {
      Promise.resolve().then(() => {
        if (!cancelled) {
          setError('无效的报告编号')
          setLoading(false)
        }
      })
      return () => {
        cancelled = true
      }
    }

    getAssessment(parsedId)
      .then((data) => {
        if (!cancelled) {
          setAssessment(data)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '加载报告失败')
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
  }, [assessmentId])

  async function handleInterpret() {
    if (!assessment || interpretLoading) {
      return
    }
    setInterpretError(null)
    setInterpretLoading(true)
    try {
      const result = await interpretAssessment(assessment.id)
      setInterpretation(result)
    } catch (err: unknown) {
      setInterpretError(err instanceof Error ? err.message : '生成解读失败')
    } finally {
      setInterpretLoading(false)
    }
  }

  if (loading) {
    return <p className="status-banner">正在加载测评报告…</p>
  }

  if (error || !assessment) {
    return (
      <div className="status-banner status-banner--error" role="alert">
        <p>报告加载失败：{error ?? '记录不存在'}</p>
        <Link className="mc-btn mc-btn--secondary mc-btn--sm" to="/history">
          查看历史记录
        </Link>
      </div>
    )
  }

  const { report } = assessment

  return (
    <section className="report-layout">
      {report.crisis_alert && (
        <CrisisAlert message={report.crisis_alert} resources={report.resources} />
      )}

      <PageHeader
        eyebrow="测评结果"
        title={report.headline}
        actions={
          <Button variant="secondary" size="sm" onClick={() => window.print()}>
            打印 / 导出 PDF
          </Button>
        }
      />

      <div className="report-score-row">
        <Badge tone={assessment.crisis_flag ? 'danger' : 'accent'}>
          {assessment.total_score} / {assessment.max_score} 分 · {assessment.band.label}
        </Badge>
        {assessment.crisis_flag && <Badge tone="danger">危机提示</Badge>}
      </div>

      <Card>
        <h3>这意味着什么</h3>
        <p style={{ marginTop: 'var(--space-2)' }}>{report.interpretation}</p>
      </Card>

      <Card>
        <h3>可以怎么做</h3>
        <ul className="report-list">
          {report.suggestions.map((suggestion) => (
            <li key={suggestion}>{suggestion}</li>
          ))}
        </ul>
      </Card>

      <Card>
        <div className="report-section-head">
          <h3>让 AI 再解释一下</h3>
          {!interpretation && !assessment.crisis_flag && (
            <Button
              variant="secondary"
              size="sm"
              className="no-print"
              onClick={() => void handleInterpret()}
              disabled={interpretLoading}
            >
              {interpretLoading ? '生成中…' : '生成解读'}
            </Button>
          )}
        </div>

        {assessment.crisis_flag && (
          <p className="hint-text">危机提示优先，暂不生成 AI 解读。</p>
        )}

        {interpretation && (
          <>
            <p className="ai-interpretation">{interpretation.interpretation}</p>
            <CitationList citations={interpretation.citations} />
            {!interpretation.llm_used && (
              <p className="hint-text">AI 暂不可用，以上是规则报告的解释。</p>
            )}
          </>
        )}

        {interpretError && (
          <p className="form-error" role="alert">
            {interpretError}
          </p>
        )}
      </Card>

      <p className="hint-text">{report.disclaimer}</p>

      <div className="questionnaire-actions no-print">
        <Link className="mc-btn mc-btn--secondary" to="/history">
          查看历史记录
        </Link>
        <Link className="mc-btn mc-btn--ghost" to="/">
          返回首页
        </Link>
      </div>
    </section>
  )
}

function Report() {
  const { id = '' } = useParams<{ id: string }>()
  return <ReportInner key={id} assessmentId={id} />
}

export default Report
