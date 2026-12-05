import { Link } from 'react-router-dom'
import { Badge } from '../components/ui/Badge'
import { Card } from '../components/ui/Card'
import { PageHeader } from '../components/ui/PageHeader'

interface PlaceholderPageProps {
  eyebrow: string
  title: string
  description: string
  milestone: string
  highlights: string[]
}

function PlaceholderPage({
  eyebrow,
  title,
  description,
  milestone,
  highlights,
}: PlaceholderPageProps) {
  return (
    <section className="page-stack reading-width">
      <PageHeader
        eyebrow={eyebrow}
        title={title}
        description={description}
        actions={<Badge tone="warm">{milestone} 建设中</Badge>}
      />

      <Card>
        <h3>本页规划内容</h3>
        <ul className="report-list">
          {highlights.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </Card>

      <div>
        <Link className="mc-btn mc-btn--secondary" to="/">
          返回首页
        </Link>
      </div>
    </section>
  )
}

export default PlaceholderPage
