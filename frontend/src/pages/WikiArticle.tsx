import { useEffect, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import { Link, useLocation, useParams } from 'react-router-dom'
import remarkGfm from 'remark-gfm'
import { getWikiArticle } from '../api'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'
import type { WikiArticleDetail } from '../types'

function WikiArticleInner({ slug }: { slug: string }) {
  const { hash } = useLocation()
  const [article, setArticle] = useState<WikiArticleDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const targetAnchor = hash.startsWith('#') ? hash.slice(1) : ''

  useEffect(() => {
    let cancelled = false
    getWikiArticle(slug)
      .then((data) => {
        if (!cancelled) {
          setArticle(data)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : '加载文章失败')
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
  }, [slug])

  useEffect(() => {
    if (!article || !targetAnchor) {
      return
    }
    const element = document.getElementById(targetAnchor)
    if (element && typeof element.scrollIntoView === 'function') {
      element.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }, [article, targetAnchor])

  if (loading) {
    return <p className="status-banner">正在加载知识库文章…</p>
  }

  if (error || !article) {
    return (
      <div className="status-banner status-banner--error" role="alert">
        <p>{error ?? '未找到这篇文章'}</p>
        <Link className="mc-btn mc-btn--secondary mc-btn--sm" to="/wiki">
          返回知识库
        </Link>
      </div>
    )
  }

  return (
    <section className="page-stack reading-width">
      <PageHeader
        eyebrow="心理自助指南"
        title={article.title}
        description={article.summary}
        actions={
          <Link className="mc-btn mc-btn--ghost mc-btn--sm" to="/wiki">
            返回知识库
          </Link>
        }
      />

      <div className="wiki-tag-row">
        {article.tags.map((tag) => (
          <Badge key={tag} tone="accent">
            {tag}
          </Badge>
        ))}
      </div>

      {article.sections.length > 1 && (
        <Card variant="alt" className="wiki-toc">
          <p className="citation-title">本文目录</p>
          <ol className="wiki-toc-list">
            {article.sections.map((sec) => (
              <li key={sec.anchor}>
                <a
                  href={`#${sec.anchor}`}
                  className={targetAnchor === sec.anchor ? 'is-active' : undefined}
                >
                  {sec.index === 0 && sec.title === article.title ? '导语与安全提示' : sec.title}
                </a>
              </li>
            ))}
          </ol>
        </Card>
      )}

      <article className="wiki-article-body">
        {article.sections.map((sec) => {
          const isHighlighted = targetAnchor === sec.anchor
          const showHeading = !(sec.index === 0 && sec.title === article.title)
          return (
            <section
              key={sec.anchor}
              id={sec.anchor}
              className={`mc-card wiki-section ${isHighlighted ? 'is-highlighted' : ''}`.trim()}
            >
              {showHeading && <h2 className="wiki-section-heading">{sec.title}</h2>}
              <div className="wiki-markdown">
                <ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml>
                  {sec.markdown}
                </ReactMarkdown>
              </div>
            </section>
          )
        })}
      </article>

      {article.scale_links.length > 0 && (
        <Card variant="alt">
          <h3 style={{ marginBottom: 'var(--space-2)' }}>相关量表与自我探索</h3>
          <div className="settings-actions">
            {article.scale_links.map((link) => (
              <Link key={link.to} className="mc-btn mc-btn--secondary mc-btn--sm" to={link.to}>
                {link.label}
              </Link>
            ))}
          </div>
        </Card>
      )}

      {article.related.length > 0 && (
        <div className="page-stack">
          <h3>延伸阅读</h3>
          <div className="home-grid">
            {article.related.map((rel) => (
              <Link
                key={rel.slug}
                to={`/wiki/${encodeURIComponent(rel.slug)}`}
                className="mc-card history-row"
              >
                <div>
                  <p className="history-row-title">{rel.title}</p>
                  <p className="hint-text">{rel.summary}</p>
                </div>
              </Link>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}

function WikiArticle() {
  const { slug = '' } = useParams<{ slug: string }>()
  return <WikiArticleInner key={slug} slug={slug} />
}

export default WikiArticle
