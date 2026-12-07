import { Link } from 'react-router-dom'
import type { Citation } from '../types'

interface CitationListProps {
  citations: Citation[]
}

function sourceToSlug(source: string): string {
  const filename = source.split('/').pop() ?? source
  return filename.replace(/\.md$/i, '')
}

function CitationList({ citations }: CitationListProps) {
  if (citations.length === 0) {
    return null
  }

  return (
    <div className="citation-list">
      <p className="citation-title">参考资料（点击跳转原文对应小节）</p>
      <ul>
        {citations.map((citation) => {
          const slug = sourceToSlug(citation.source)
          const sectionIndex = citation.section_index ?? 0
          const href = `/wiki/${encodeURIComponent(slug)}#s${sectionIndex}`
          return (
            <li key={citation.chunk_id}>
              <Link className="citation-link" to={href}>
                <span className="citation-index">[{citation.index}]</span>
                <span>
                  {citation.title} / {citation.section}
                </span>
                <span className="citation-source">{citation.source}</span>
              </Link>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export default CitationList
