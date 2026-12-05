import { Link } from 'react-router-dom'
import { EmptyState } from '../components/ui/EmptyState'

function NotFound() {
  return (
    <EmptyState
      title="页面不存在（404）"
      description="你访问的地址可能已移动或拼写有误。"
      action={
        <Link className="mc-btn mc-btn--primary" to="/">
          回到首页
        </Link>
      }
    />
  )
}

export default NotFound
