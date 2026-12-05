import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listAssessments } from '../api'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { EmptyState } from '../components/ui/EmptyState'
import { PageHeader } from '../components/ui/PageHeader'
import type { AssessmentSummary } from '../types'

const PAGE_SIZE = 20

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString('zh-CN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

function History() {
  const [items, setItems] = useState<AssessmentSummary[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [loadingMore, setLoadingMore] = useState(false)
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    let cancelled = false

    listAssessments(PAGE_SIZE, 0)
      .then((data) => {
        if (!cancelled) {
          setItems(data.items)
          setTotal(data.total)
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
  }, [reloadKey])

  function handleRetry() {
    setLoading(true)
    setError(null)
    setReloadKey((key) => key + 1)
  }

  async function handleLoadMore() {
    if (loadingMore) {
      return
    }
    setLoadingMore(true)
    setError(null)
    try {
      const data = await listAssessments(PAGE_SIZE, items.length)
      setItems((previous) => [...previous, ...data.items])
      setTotal(data.total)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '加载更多失败')
    } finally {
      setLoadingMore(false)
    }
  }

  if (loading) {
    return <p className="status-banner">正在加载历史记录…</p>
  }

  if (error && items.length === 0) {
    return (
      <div className="status-banner status-banner--error" role="alert">
        <p>历史记录加载失败：{error}</p>
        <Button variant="secondary" size="sm" onClick={handleRetry}>
          重试
        </Button>
      </div>
    )
  }

  if (items.length === 0) {
    return (
      <EmptyState
        title="还没有测评记录"
        description="完成一次 PHQ-9 或 GAD-7 量表后，结果会保存在本机历史里方便回顾。"
        action={
          <Link className="mc-btn mc-btn--primary" to="/">
            去做一次测评
          </Link>
        }
      />
    )
  }

  return (
    <section className="page-stack">
      <PageHeader
        eyebrow="本机记录"
        title="历史测评"
        description={`共 ${total} 次测评，点击任意一条可查看完整报告。`}
      />

      <div className="history-list">
        {items.map((item) => (
          <Link
            key={item.id}
            to={`/report/${item.id}`}
            className="mc-card history-row"
          >
            <div>
              <p className="history-row-title">{item.scale_name}</p>
              <div className="history-row-meta">
                <span>
                  {item.total_score} / {item.max_score} 分 · {item.band_label}
                </span>
                {item.crisis_flag && <Badge tone="danger">危机提示</Badge>}
              </div>
            </div>
            <span className="hint-text">{formatDate(item.created_at)}</span>
          </Link>
        ))}
      </div>

      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}

      {items.length < total && (
        <div>
          <Button
            variant="secondary"
            onClick={() => void handleLoadMore()}
            disabled={loadingMore}
          >
            {loadingMore ? '加载中…' : '加载更多'}
          </Button>
        </div>
      )}
    </section>
  )
}

export default History
