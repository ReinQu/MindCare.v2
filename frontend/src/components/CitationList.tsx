import type { Citation } from '../types'

interface CitationListProps {
  citations: Citation[]
}

function CitationList({ citations }: CitationListProps) {
  if (citations.length === 0) {
    return null
  }

  return (
    <div className="citation-list">
      <p className="citation-title">参考资料</p>
      <ul>
        {citations.map((citation) => (
          <li key={citation.chunk_id}>
            <span className="citation-index">[{citation.index}]</span>
            <span>
              {citation.title} / {citation.section}
            </span>
            <span className="citation-source">{citation.source}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default CitationList
