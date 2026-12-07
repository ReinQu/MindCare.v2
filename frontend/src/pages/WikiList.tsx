import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { listWikiArticles, searchKnowledge } from '../api'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import { Skeleton } from '../components/ui/Skeleton'
import type { KnowledgeHit, WikiArticleSummary } from '../types'

function sourceToSlug(source: string): string {
  const filename = source.split('/').pop() ?? source
  return filename.replace(/\.md$/i, '')
}

function WikiList() {
  const [articles, setArticles] = useState<WikiArticleSummary[]>([])
  const [selectedTag, setSelectedTag] = useState<string>('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [query, setQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [searchHits, setSearchHits] = useState<KnowledgeHit[] | null>(null)
  const [searchError, setSearchError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    listWikiArticles()
      .then((data) => {
        if (!cancelled) {
          setArticles(data.items)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '加载知识库文章失败')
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

  const allTags = useMemo(() => {
    const set = new Set<string>()
    for (const item of articles) {
      for (const tag of item.tags) {
        set.add(tag)
      }
    }
    return Array.from(set)
  }, [articles])

  const visibleArticles = useMemo(() => {
    if (!selectedTag) {
      return articles
    }
    return articles.filter((item) => item.tags.includes(selectedTag))
  }, [articles, selectedTag])

  async function handleSearch(event: FormEvent) {
    event.preventDefault()
    const cleaned = query.trim()
    if (!cleaned) {
      setSearchHits(null)
      setSearchError(null)
      return
    }
    setSearching(true)
    setSearchError(null)
    try {
      const res = await searchKnowledge(cleaned, 5)
      setSearchHits(res.items)
    } catch (err: unknown) {
      setSearchHits(null)
      setSearchError(err instanceof Error ? err.message : '语义检索暂不可用')
    } finally {
      setSearching(false)
    }
  }

  return (
    <section className="page-stack">
      <PageHeader
        eyebrow="自助知识库"
        title="心理自助指南 Wiki"
        description="10 篇克制、实用的中文自助参考文章。支持按主题筛选或语义检索，AI 回答里的引用也可以直接跳回对应小节。"
      />

      <Card variant="alt">
        <form className="wiki-search-form" onSubmit={handleSearch}>
          <input
            type="search"
            className="field-control"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="输入困扰做语义检索（如：睡不着、拖延怎么拆第一步、如何设边界）…"
            aria-label="语义搜索知识库"
          />
          <Button type="submit" disabled={searching}>
            {searching ? '检索中…' : '语义搜索'}
          </Button>
          {searchHits !== null && (
            <Button
              variant="ghost"
              onClick={() => {
                setQuery('')
                setSearchHits(null)
                setSearchError(null)
              }}
            >
              清空
            </Button>
          )}
        </form>

        {searchError && (
          <p className="form-error" role="alert" style={{ marginTop: 'var(--space-2)' }}>
            {searchError}
          </p>
        )}

        {searchHits !== null && (
          <div className="wiki-search-results">
            <p className="hint-text">找到 {searchHits.length} 个相关片段（点击直达对应小节）：</p>
            {searchHits.length === 0 ? (
              <p className="hint-text">没有找到高相关片段，可以换个说法试试。</p>
            ) : (
              <div className="history-list">
                {searchHits.map((hit) => {
                  const slug = sourceToSlug(hit.source)
                  return (
                    <Link
                      key={hit.chunk_id}
                      to={`/wiki/${encodeURIComponent(slug)}#s${hit.section_index}`}
                      className="mc-card history-row"
                    >
                      <div>
                        <p className="history-row-title">
                          {hit.title} / {hit.section}
                        </p>
                        <p className="hint-text">{hit.text.slice(0, 120)}…</p>
                      </div>
                      <Badge tone="accent">相关度 {Math.round(hit.score * 100)}%</Badge>
                    </Link>
                  )
                })}
              </div>
            )}
          </div>
        )}
      </Card>

      {allTags.length > 0 && (
        <div className="preset-chips" role="group" aria-label="按主题筛选">
          <button
            type="button"
            className={`preset-chip ${selectedTag === '' ? 'is-active' : ''}`.trim()}
            onClick={() => setSelectedTag('')}
          >
            全部（{articles.length}）
          </button>
          {allTags.map((tag) => (
            <button
              key={tag}
              type="button"
              className={`preset-chip ${selectedTag === tag ? 'is-active' : ''}`.trim()}
              onClick={() => setSelectedTag(tag)}
            >
              {tag}
            </button>
          ))}
        </div>
      )}

      {loading && (
        <div className="home-grid">
          <Card>
            <Skeleton height="1.4rem" width="65%" />
            <Skeleton height="1rem" width="90%" />
          </Card>
          <Card>
            <Skeleton height="1.4rem" width="65%" />
            <Skeleton height="1rem" width="90%" />
          </Card>
        </div>
      )}

      {!loading && error && (
        <div className="status-banner status-banner--error" role="alert">
          <p>{error}</p>
        </div>
      )}

      {!loading && !error && (
        <div className="home-grid">
          {visibleArticles.map((article) => (
            <Card key={article.slug} className="scale-card">
              <div>
                <div className="wiki-tag-row">
                  {article.tags.map((tag) => (
                    <Badge key={tag} tone="neutral">
                      {tag}
                    </Badge>
                  ))}
                </div>
                <h2 className="explore-card-title">{article.title}</h2>
                <p className="hint-text">{article.summary}</p>
              </div>
              <div className="wiki-card-footer">
                <span className="hint-text">{article.section_count} 个小节</span>
                <Link
                  className="mc-btn mc-btn--secondary mc-btn--sm"
                  to={`/wiki/${encodeURIComponent(article.slug)}`}
                >
                  阅读全文
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </section>
  )
}

export default WikiList
