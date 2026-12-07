import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listAssessments, listScales } from '../api'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import type { AssessmentSummary, ScaleSummary } from '../types'

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })
}

function Home() {
  const [scales, setScales] = useState<ScaleSummary[]>([])
  const [recent, setRecent] = useState<AssessmentSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let cancelled = false

    Promise.all([
      listScales(),
      listAssessments(1, 0).catch(() => ({ items: [], total: 0 })),
    ])
      .then(([scaleList, assessmentList]) => {
        if (cancelled) {
          return
        }
        setScales(scaleList)
        setRecent(assessmentList.items[0] ?? null)
        setError(null)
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
  }, [reloadKey])

  function handleRetry() {
    setLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="心理健康自助参考"
        title="选择一份量表，或开始一次对话"
        description="请回想过去两周的真实感受，按第一反应作答。所有结果均只作自助参考，不构成诊断或治疗。"
      />

      {loading && (
        <div className="home-grid">
          <Card>
            <Skeleton height="1.5rem" width="55%" />
            <Skeleton height="1rem" width="75%" />
          </Card>
          <Card>
            <Skeleton height="1.5rem" width="55%" />
            <Skeleton height="1rem" width="75%" />
          </Card>
        </div>
      )}

      {!loading && error && (
        <div className="status-banner status-banner--error" role="alert">
          <p>量表加载失败：{error}</p>
          <p className="hint-text">请确认后端已启动：uvicorn app.main:app --reload</p>
          <Button variant="secondary" size="sm" onClick={handleRetry}>
            重试
          </Button>
        </div>
      )}

      {!loading && !error && (
        <>
          {recent && (
            <Card variant="alt" className="recent-card">
              <div>
                <p className="hint-text">最近一次测评 · {formatDate(recent.created_at)}</p>
                <h3>
                  {recent.scale_name}：{recent.total_score} / {recent.max_score} 分
                </h3>
                <div className="scale-card-meta">
                  <Badge tone={recent.crisis_flag ? 'danger' : 'accent'}>
                    {recent.band_label}
                  </Badge>
                  {recent.crisis_flag && <Badge tone="danger">含危机提示</Badge>}
                </div>
              </div>
              <Link className="mc-btn mc-btn--secondary" to={`/report/${recent.id}`}>
                查看报告
              </Link>
            </Card>
          )}

          <div className="home-grid">
            {scales.map((scale) => (
              <Card key={scale.id} className="scale-card">
                <div>
                  <h3>{scale.name}</h3>
                  <p className="scale-card-meta">
                    <span>{scale.question_count} 道题</span>
                    <span>·</span>
                    <span>满分 {scale.max_score}</span>
                  </p>
                </div>
                <div>
                  <Link className="mc-btn mc-btn--primary" to={`/assess/${scale.id}`}>
                    开始测评
                  </Link>
                </div>
              </Card>
            ))}

            <Card variant="alt" className="scale-card">
              <div>
                <h3>自我探索</h3>
                <p className="scale-card-meta">
                  关系担心/距离感 · 保护方式自查 · 引导式自由书写（非诊断）
                </p>
              </div>
              <div>
                <Link className="mc-btn mc-btn--secondary" to="/explore">
                  进入探索
                </Link>
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}

export default Home
