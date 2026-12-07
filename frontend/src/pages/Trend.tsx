import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getTrend } from '../api'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { PageHeader } from '../components/ui/PageHeader'
import type { TrendResponse } from '../types'

const SCALE_TABS = [
  { id: 'phq9', label: 'PHQ-9 抑郁筛查' },
  { id: 'gad7', label: 'GAD-7 焦虑筛查' },
]

const DIRECTION_LABEL: Record<TrendResponse['summary']['direction'], string> = {
  improved: '较上次改善',
  stable: '与上次持平',
  worsened: '较上次上升',
  insufficient: '样本不足',
}

function formatShortDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value.slice(0, 10)
  }
  return `${date.getMonth() + 1}/${date.getDate()}`
}

function formatFullDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })
}

function TrendSvgChart({ data }: { data: TrendResponse }) {
  const width = 640
  const height = 260
  const padLeft = 44
  const padRight = 24
  const padTop = 20
  const padBottom = 36
  const plotW = width - padLeft - padRight
  const plotH = height - padTop - padBottom

  const maxScore = Math.max(1, data.max_score)
  const count = data.points.length

  const mapX = (index: number) =>
    count <= 1 ? padLeft + plotW / 2 : padLeft + (index / (count - 1)) * plotW
  const mapY = (score: number) => padTop + plotH - (score / maxScore) * plotH

  const polylinePoints = data.points
    .map((pt, idx) => `${mapX(idx).toFixed(1)},${mapY(pt.total_score).toFixed(1)}`)
    .join(' ')

  return (
    <div className="trend-svg-wrap">
      <svg
        className="trend-svg"
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`${data.scale_name} 趋势折线图，共 ${count} 次测评`}
      >
        <rect
          x={padLeft}
          y={padTop}
          width={plotW}
          height={plotH}
          rx="6"
          fill="var(--surface-alt)"
          stroke="var(--border)"
        />

        {data.reference_lines.map((line) => {
          const y = mapY(line.score)
          return (
            <g key={line.score}>
              <line
                x1={padLeft}
                y1={y}
                x2={padLeft + plotW}
                y2={y}
                stroke="var(--border)"
                strokeDasharray="4 4"
              />
              <text x={padLeft - 8} y={y + 4} textAnchor="end" className="quadrant-label">
                {line.score}
              </text>
              <text x={padLeft + plotW - 6} y={y - 4} textAnchor="end" className="quadrant-label">
                {line.label}
              </text>
            </g>
          )
        })}

        <text x={padLeft - 8} y={mapY(0) + 4} textAnchor="end" className="quadrant-label">
          0
        </text>
        <text x={padLeft - 8} y={mapY(maxScore) + 4} textAnchor="end" className="quadrant-label">
          {maxScore}
        </text>

        <polyline
          fill="none"
          stroke="var(--accent)"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          points={polylinePoints}
        />

        {data.points.map((pt, idx) => {
          const cx = mapX(idx)
          const cy = mapY(pt.total_score)
          return (
            <g key={pt.id}>
              <circle
                cx={cx}
                cy={cy}
                r={pt.crisis_flag ? 6 : 4.5}
                fill={pt.crisis_flag ? 'var(--danger)' : 'var(--accent)'}
                stroke="var(--surface)"
                strokeWidth="2"
              >
                <title>
                  {formatFullDate(pt.created_at)}：{pt.total_score} / {pt.max_score} 分（
                  {pt.band_label}）{pt.crisis_flag ? ' · 含危机提示' : ''}
                </title>
              </circle>
              <text x={cx} y={height - 12} textAnchor="middle" className="quadrant-label">
                {formatShortDate(pt.created_at)}
              </text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}

function TrendInner({ scaleId }: { scaleId: string }) {
  const [data, setData] = useState<TrendResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    getTrend(scaleId, 30)
      .then((res) => {
        if (!cancelled) {
          setData(res)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '加载趋势失败')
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

  if (loading) {
    return <p className="status-banner">正在加载测评趋势…</p>
  }

  if (error || !data) {
    return (
      <div className="status-banner status-banner--error" role="alert">
        <p>{error ?? '趋势数据加载失败'}</p>
      </div>
    )
  }

  if (data.points.length < 2) {
    return (
      <EmptyState
        title="完成至少 2 次测评即可绘制趋势曲线"
        description={`当前 ${data.scale_name} 仅有 ${data.points.length} 条记录。建议每隔一两周复测一次，观察情绪负荷的变化趋势。`}
        action={
          <Link className="mc-btn mc-btn--primary" to={`/assess/${data.scale_id}`}>
            去做一次 {data.scale_name}
          </Link>
        }
      />
    )
  }

  const { summary } = data
  const deltaText =
    summary.delta === null
      ? '—'
      : summary.delta > 0
        ? `+${summary.delta}`
        : String(summary.delta)

  return (
    <div className="page-stack">
      <div className="trend-kpi-grid">
        <Card variant="alt" className="trend-kpi">
          <span className="hint-text">最近一次分数</span>
          <strong>
            {summary.latest_score} / {data.max_score}
          </strong>
        </Card>
        <Card variant="alt" className="trend-kpi">
          <span className="hint-text">较上次变化</span>
          <strong>{deltaText}</strong>
        </Card>
        <Card variant="alt" className="trend-kpi">
          <span className="hint-text">趋势方向</span>
          <Badge
            tone={
              summary.direction === 'improved'
                ? 'accent'
                : summary.direction === 'worsened'
                  ? 'warm'
                  : 'neutral'
            }
          >
            {DIRECTION_LABEL[summary.direction]}
          </Badge>
        </Card>
        <Card variant="alt" className="trend-kpi">
          <span className="hint-text">累计测评</span>
          <strong>{summary.count} 次</strong>
        </Card>
      </div>

      <Card>
        <div className="report-section-head">
          <h2>{data.scale_name} · 历次分数曲线</h2>
          <span className="hint-text">红点表示该次测评触发了危机提示（不补零）</span>
        </div>
        <TrendSvgChart data={data} />
      </Card>

      <Card>
        <h3 style={{ marginBottom: 'var(--space-2)' }}>明细数据表（可访问视图）</h3>
        <div className="usage-table-wrap">
          <table className="usage-table">
            <thead>
              <tr>
                <th>测评时间</th>
                <th>总分</th>
                <th>参考分级</th>
                <th>危机提示</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {[...data.points].reverse().map((pt) => (
                <tr key={pt.id}>
                  <td>{formatFullDate(pt.created_at)}</td>
                  <td>
                    {pt.total_score} / {pt.max_score}
                  </td>
                  <td>{pt.band_label}</td>
                  <td>
                    {pt.crisis_flag ? (
                      <Badge tone="danger">有危机提示</Badge>
                    ) : (
                      <span className="hint-text">无</span>
                    )}
                  </td>
                  <td>
                    <Link to={`/report/${pt.id}`}>查看报告</Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}

function Trend() {
  const [scaleId, setScaleId] = useState('phq9')

  return (
    <section className="page-stack">
      <PageHeader
        eyebrow="阶段回顾"
        title="量表测评趋势"
        description="按真实测评时间呈现 PHQ-9 / GAD-7 分数走势与分级参考带。分数仅作自我观察参考，不构成诊断。"
      />

      <div className="preset-chips" role="tablist" aria-label="切换量表">
        {SCALE_TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={scaleId === tab.id}
            className={`preset-chip ${scaleId === tab.id ? 'is-active' : ''}`.trim()}
            onClick={() => setScaleId(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <TrendInner key={scaleId} scaleId={scaleId} />
    </section>
  )
}

export default Trend
