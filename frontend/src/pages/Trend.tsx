import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { generateTrendAiAnalysis, getLlmSettings, getTrend } from '../api'
import CitationList from '../components/CitationList'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { PageHeader } from '../components/ui/PageHeader'
import type { LLMSettings, TrendAiAnalysis, TrendAnalysis, TrendResponse } from '../types'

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

const ANALYSIS_LEVEL_META: Record<
  TrendAnalysis['level'],
  { label: string; tone: 'accent' | 'warm' | 'danger' }
> = {
  calm: { label: '状态平稳', tone: 'accent' },
  watch: { label: '持续留意', tone: 'warm' },
  priority: { label: '优先关注', tone: 'danger' },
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

function TrendAnalysisSection({
  data,
  llmSettings,
}: {
  data: TrendResponse
  llmSettings: LLMSettings | null
}) {
  const [mode, setMode] = useState<'rule' | 'ai'>('rule')
  const [aiResult, setAiResult] = useState<TrendAiAnalysis | null>(null)
  const [aiLoading, setAiLoading] = useState(false)
  const [aiError, setAiError] = useState<string | null>(null)

  const latestPoint = data.points[data.points.length - 1]
  const latestCrisis = Boolean(latestPoint?.crisis_flag)
  const activeProvider = llmSettings?.providers.find((p) => p.id === llmSettings.provider)
  const aiReady = Boolean(
    llmSettings &&
      llmSettings.provider !== 'mock' &&
      (!activeProvider?.requires_key || llmSettings.has_api_key),
  )

  const runAiAnalysis = useCallback(async () => {
    setAiLoading(true)
    setAiError(null)
    try {
      const result = await generateTrendAiAnalysis(data.scale_id, 30)
      setAiResult(result)
    } catch (err: unknown) {
      setAiError(err instanceof Error ? err.message : 'AI 趋势分析生成失败，请稍后重试')
    } finally {
      setAiLoading(false)
    }
  }, [data.scale_id])

  function handleSelectMode(nextMode: 'rule' | 'ai') {
    setMode(nextMode)
    if (nextMode === 'ai' && aiReady && !latestCrisis && !aiResult && !aiLoading) {
      void runAiAnalysis()
    }
  }

  const ruleAnalysis = data.analysis
  const levelMeta = ruleAnalysis ? ANALYSIS_LEVEL_META[ruleAnalysis.level] : null

  return (
    <Card className="trend-analysis-card">
      <div className="trend-analysis-head">
        <div className="trend-analysis-title-row">
          <h2>趋势解读与建议</h2>
          {mode === 'rule' && levelMeta && (
            <Badge tone={levelMeta.tone}>{levelMeta.label}</Badge>
          )}
          {mode === 'ai' && aiReady && llmSettings && (
            <Badge tone="accent">
              {activeProvider?.label ?? llmSettings.provider} · {llmSettings.model}
            </Badge>
          )}
        </div>

        <div className="trend-mode-switch" role="group" aria-label="切换分析模式">
          <button
            type="button"
            className={`trend-mode-btn ${mode === 'rule' ? 'is-active' : ''}`.trim()}
            onClick={() => handleSelectMode('rule')}
            aria-pressed={mode === 'rule'}
          >
            规则分析
          </button>
          <button
            type="button"
            className={`trend-mode-btn ${mode === 'ai' ? 'is-active' : ''}`.trim()}
            onClick={() => handleSelectMode('ai')}
            aria-pressed={mode === 'ai'}
          >
            AI 深度分析
          </button>
        </div>
      </div>

      {mode === 'rule' && ruleAnalysis && (
        <div className="trend-analysis-body">
          <h3 className="trend-analysis-headline">{ruleAnalysis.headline}</h3>
          <p className="trend-analysis-overview">{ruleAnalysis.overview}</p>

          <ul className="trend-suggestion-list">
            {ruleAnalysis.suggestions.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>

          {ruleAnalysis.crisis_reminder && (
            <div
              className={`trend-crisis-note ${latestCrisis ? 'trend-crisis-note--priority' : ''}`.trim()}
              role={latestCrisis ? 'alert' : 'note'}
            >
              {ruleAnalysis.crisis_reminder}
            </div>
          )}

          <div className="trend-analysis-actions">
            <Link className="mc-btn mc-btn--secondary mc-btn--sm" to="/chat">
              去问答聊聊近期感受
            </Link>
            <Link className="mc-btn mc-btn--ghost mc-btn--sm" to="/wiki">
              浏览自助知识库
            </Link>
          </div>
        </div>
      )}

      {mode === 'ai' && (
        <div className="trend-analysis-body">
          {latestCrisis ? (
            <div className="trend-crisis-note trend-crisis-note--priority" role="alert">
              最近一次测评含危机提示，安全支持优先于 AI 分析。请优先拨打 12356（全国心理援助热线）、
              120 或 110，并联系身边可信任的人陪伴。
            </div>
          ) : !aiReady ? (
            <div className="trend-ai-setup">
              <p className="trend-analysis-overview">
                当前尚未配置可用的模型 API（或正处于 Mock 离线演示模式）。配置后可按需生成结合知识库的 AI 深度趋势分析。
              </p>
              <div className="trend-analysis-actions">
                <Link className="mc-btn mc-btn--primary mc-btn--sm" to="/settings">
                  前往设置配置模型
                </Link>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setMode('rule')}
                >
                  切回规则分析
                </Button>
              </div>
            </div>
          ) : aiLoading ? (
            <p className="hint-text">正在结合历次走势与知识库生成 AI 深度分析…</p>
          ) : aiError ? (
            <div className="status-banner status-banner--error" role="alert">
              <p>AI 趋势分析暂时不可用：{aiError}</p>
              <div className="trend-analysis-actions">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void runAiAnalysis()}
                >
                  重试生成
                </Button>
                <Button variant="ghost" size="sm" onClick={() => setMode('rule')}>
                  切回规则分析
                </Button>
              </div>
            </div>
          ) : aiResult ? (
            <>
              <p className="trend-ai-text">{aiResult.analysis}</p>
              <CitationList citations={aiResult.citations} />
              <div className="trend-analysis-actions">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void runAiAnalysis()}
                >
                  重新生成
                </Button>
                <Link className="mc-btn mc-btn--ghost mc-btn--sm" to="/chat">
                  带着这份分析去问答
                </Link>
              </div>
              <p className="hint-text">{aiResult.disclaimer}</p>
            </>
          ) : null}
        </div>
      )}
    </Card>
  )
}

function TrendInner({
  scaleId,
  llmSettings,
}: {
  scaleId: string
  llmSettings: LLMSettings | null
}) {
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

      {data.analysis && <TrendAnalysisSection data={data} llmSettings={llmSettings} />}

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
  const [llmSettings, setLlmSettings] = useState<LLMSettings | null>(null)

  useEffect(() => {
    let cancelled = false
    getLlmSettings()
      .then((cfg) => {
        if (!cancelled) {
          setLlmSettings(cfg)
        }
      })
      .catch(() => {
        // 模型设置读取失败时不影响默认规则分析
      })
    return () => {
      cancelled = true
    }
  }, [])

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

      <TrendInner key={scaleId} scaleId={scaleId} llmSettings={llmSettings} />
    </section>
  )
}

export default Trend
