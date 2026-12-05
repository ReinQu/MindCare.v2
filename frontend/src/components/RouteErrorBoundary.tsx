import { Link, isRouteErrorResponse, useRouteError } from 'react-router-dom'
import { AppShell } from './AppShell'
import { EmptyState } from './ui/EmptyState'

export function RouteErrorBoundary() {
  const error = useRouteError()
  let message = '页面加载时发生了意外错误，请返回首页重试。'

  if (isRouteErrorResponse(error)) {
    message = `${error.status} ${error.statusText}`
  } else if (error instanceof Error) {
    message = error.message
  }

  return (
    <AppShell>
      <EmptyState
        title="页面暂时打不开"
        description={message}
        action={
          <Link className="mc-btn mc-btn--primary" to="/">
            回到首页
          </Link>
        }
      />
    </AppShell>
  )
}
