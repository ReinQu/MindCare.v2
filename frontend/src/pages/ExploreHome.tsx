import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listExploreAssessments, listExploreScales } from '../api'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import type { ExploreAssessment, ExploreScaleSummary } from '../types'

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString('zh-CN', { dateStyle: 'medium', timeStyle: 'short' })
}

function ExploreHome() {
  const [scales, setScales] = useState<ExploreScaleSummary[]>([])
  const [recentAssessments, setRecentAssessments] = useState<ExploreAssessment[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    Promise.all([
      listExploreScales(),
      listExploreAssessments(undefined, 5, 0).catch(() => ({ items: [], total: 0 })),
    ])
      .then(([scaleItems, history]) => {
        if (cancelled) {
          return
        }
        setScales(scaleItems)
        setRecentAssessments(history.items)
        setError(null)
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '加载自我探索模块失败')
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
  }, [])

  return (
    <section className="page-stack">
      <PageHeader
        eyebrow="动力学启发的自我探索"
        title="看见情绪背后的保护意图"
        description="这里不是心理测验或临床诊断，也不贴人格标签——而是帮你温和留意自己在关系与压力下常见的自动保护方式。"
      />

      <div className="explore-notice" role="note">
        <Badge tone="warm">非诊断 · 未经专业审校</Badge>
        <span>
          本模块题目与反思文案尚未经过持证心理咨询师或精神科专业人员审校，仅用于日常自我觉察；若持续痛苦或处于危机，请优先联系专业支持或拨打 12356 / 120。
        </span>
      </div>

      {loading && (
        <div className="home-grid">
          <Card>
            <Skeleton height="1.4rem" width="60%" />
            <Skeleton height="1rem" width="85%" />
          </Card>
          <Card>
            <Skeleton height="1.4rem" width="60%" />
            <Skeleton height="1rem" width="85%" />
          </Card>
        </div>
      )}

      {!loading && error && (
        <div className="status-banner status-banner--error" role="alert">
          <p>{error}</p>
        </div>
      )}

      {!loading && !error && (
        <>
          <div className="home-grid">
            {scales.map((scale) => (
              <Card key={scale.kind} className="scale-card">
                <div>
                  <Badge tone="accent">{scale.dimension_count} 个连续维度</Badge>
                  <h2 className="explore-card-title">{scale.name}</h2>
                  <p className="hint-text">{scale.subtitle}</p>
                </div>
                <div>
                  <Link className="mc-btn mc-btn--primary" to={`/explore/${scale.kind}`}>
                    开始自查
                  </Link>
                </div>
              </Card>
            ))}

            <Card variant="alt" className="scale-card">
              <div>
                <Badge tone="warm">结构化反思</Badge>
                <h2 className="explore-card-title">引导式自由书写</h2>
                <p className="hint-text">
                  从 3 张当下引导卡里选一张写下来，获得温和观察、最小实验与开放式问题（危机信号即时拦截）。
                </p>
              </div>
              <div>
                <Link className="mc-btn mc-btn--secondary" to="/explore/reflect">
                  去写一段
                </Link>
              </div>
            </Card>
          </div>

          {recentAssessments.length > 0 && (
            <div className="page-stack">
              <h2>最近自查记录</h2>
              <div className="history-list">
                {recentAssessments.map((item) => (
                  <Link
                    key={item.id}
                    to={`/explore/result/${item.id}`}
                    className="mc-card history-row"
                  >
                    <div>
                      <p className="history-row-title">{item.scale_name}</p>
                      <div className="history-row-meta">
                        <Badge tone="accent">{item.summary_label}</Badge>
                      </div>
                    </div>
                    <span className="hint-text">{formatDate(item.created_at)}</span>
                  </Link>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  )
}

export default ExploreHome
