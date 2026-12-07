import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getExploreAssessment } from '../api'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import type { ExploreAssessment, ExploreDimensionResult } from '../types'

function AttachmentQuadrantChart({ dimensions }: { dimensions: ExploreDimensionResult[] }) {
  const anx = dimensions.find((d) => d.id === 'anxiety')
  const avo = dimensions.find((d) => d.id === 'avoidance')
  if (!anx || !avo) {
    return null
  }

  // 坐标系：1..5 映射到 40..280（宽 240，高 240）
  const mapX = (val: number) => 40 + ((val - 1) / 4) * 240
  const mapY = (val: number) => 280 - ((val - 1) / 4) * 240
  const px = mapX(anx.average)
  const py = mapY(avo.average)
  const midX = mapX(3)
  const midY = mapY(3)

  return (
    <Card>
      <h2 className="explore-section-title">二维连续位置图（仅供参考，非人格类型）</h2>
      <div className="quadrant-wrap">
        <svg
          className="quadrant-svg"
          viewBox="0 0 320 320"
          role="img"
          aria-label={`焦虑维度均分 ${anx.average}，回避维度均分 ${avo.average}`}
        >
          <rect
            x="40"
            y="40"
            width="240"
            height="240"
            rx="8"
            fill="var(--surface-alt)"
            stroke="var(--border)"
          />
          <line
            x1={midX}
            y1="40"
            x2={midX}
            y2="280"
            stroke="var(--border)"
            strokeDasharray="4 4"
          />
          <line
            x1="40"
            y1={midY}
            x2="280"
            y2={midY}
            stroke="var(--border)"
            strokeDasharray="4 4"
          />

          <text x="50" y="58" className="quadrant-label">
            低焦虑 · 高回避
          </text>
          <text x="270" y="58" textAnchor="end" className="quadrant-label">
            高焦虑 · 高回避
          </text>
          <text x="50" y="270" className="quadrant-label">
            低焦虑 · 低回避
          </text>
          <text x="270" y="270" textAnchor="end" className="quadrant-label">
            高焦虑 · 低回避
          </text>

          <text x="160" y="306" textAnchor="middle" className="quadrant-axis">
            关系担心（焦虑维度 1 → 5）
          </text>
          <text
            x="16"
            y="160"
            textAnchor="middle"
            transform="rotate(-90 16 160)"
            className="quadrant-axis"
          >
            距离保护（回避维度 1 → 5）
          </text>

          <circle cx={px} cy={py} r="14" fill="var(--accent-soft)" />
          <circle cx={px} cy={py} r="7" fill="var(--accent)" />
        </svg>

        <div className="quadrant-summary">
          <p className="hint-text">
            横轴为「关系担心（焦虑维度）」：<strong>{anx.average} / 5</strong>（{anx.level}）
          </p>
          <p className="hint-text">
            纵轴为「距离保护（回避维度）」：<strong>{avo.average} / 5</strong>（{avo.level}）
          </p>
          <p className="hint-text">
            点的位置会随当下压力和关系对象而移动，不代表固定性格。
          </p>
        </div>
      </div>
    </Card>
  )
}

function ExploreResultInner({ assessmentId }: { assessmentId: string }) {
  const [record, setRecord] = useState<ExploreAssessment | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const parsed = Number(assessmentId)
    let cancelled = false

    if (!Number.isInteger(parsed) || parsed <= 0) {
      Promise.resolve().then(() => {
        if (!cancelled) {
          setError('无效的探索记录编号')
          setLoading(false)
        }
      })
      return () => {
        cancelled = true
      }
    }

    getExploreAssessment(parsed)
      .then((data) => {
        if (!cancelled) {
          setRecord(data)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '加载结果失败')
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

  if (loading) {
    return <p className="status-banner">正在加载探索结果…</p>
  }

  if (error || !record) {
    return (
      <div className="status-banner status-banner--error" role="alert">
        <p>{error ?? '探索记录不存在'}</p>
        <Link className="mc-btn mc-btn--secondary mc-btn--sm" to="/explore">
          返回探索首页
        </Link>
      </div>
    )
  }

  return (
    <section className="report-layout">
      <PageHeader
        eyebrow={record.scale_name}
        title={record.summary_label}
        description={record.summary_note}
        actions={
          <Link
            className="mc-btn mc-btn--primary"
            to={`/explore/reflect?assessmentId=${record.id}`}
          >
            带着这次结果写一段
          </Link>
        }
      />

      <div className="explore-notice" role="note">
        <Badge tone="warm">非诊断 · 未经专业审校</Badge>
        <span>{record.unreviewed_notice}</span>
      </div>

      {record.kind === 'attachment' && (
        <AttachmentQuadrantChart dimensions={record.dimensions} />
      )}

      <div className="page-stack">
        {record.dimensions.map((dim) => {
          const pct = Math.round(((dim.average - 1) / 4) * 100)
          return (
            <Card key={dim.id} className="explore-dim-card">
              <div className="report-section-head">
                <h3>{dim.name}</h3>
                <Badge tone="accent">
                  {dim.average} / 5 · {dim.level}
                </Badge>
              </div>

              <div
                className="progress-track"
                role="progressbar"
                aria-valuemin={1}
                aria-valuemax={5}
                aria-valuenow={dim.average}
              >
                <div className="progress-fill" style={{ width: `${Math.max(6, pct)}%` }} />
              </div>

              <p>{dim.note}</p>

              <div className="explore-tradeoff-grid">
                <div className="explore-tradeoff-box">
                  <span className="explore-tradeoff-label">它怎么保护你</span>
                  <p>{dim.protective_role}</p>
                </div>
                <div className="explore-tradeoff-box">
                  <span className="explore-tradeoff-label">可能带来的代价</span>
                  <p>{dim.potential_cost}</p>
                </div>
              </div>
            </Card>
          )
        })}
      </div>

      <p className="hint-text">{record.disclaimer}</p>

      <div className="questionnaire-actions">
        <Link className="mc-btn mc-btn--secondary" to="/explore">
          返回探索首页
        </Link>
        <Link
          className="mc-btn mc-btn--primary"
          to={`/explore/reflect?assessmentId=${record.id}`}
        >
          去写一段反思
        </Link>
      </div>
    </section>
  )
}

function ExploreResult() {
  const { id = '' } = useParams<{ id: string }>()
  return <ExploreResultInner key={id} assessmentId={id} />
}

export default ExploreResult
