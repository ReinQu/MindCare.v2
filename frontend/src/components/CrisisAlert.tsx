import type { CrisisResource } from '../types'

interface CrisisAlertProps {
  message: string
  resources: CrisisResource[]
}

function CrisisAlert({ message, resources }: CrisisAlertProps) {
  return (
    <aside className="crisis-alert" role="alert">
      <h2>请优先关注这条提示</h2>
      <p>{message}</p>
      <ul className="crisis-resources">
        {resources.map((resource) => (
          <li key={resource.phone}>
            <span>{resource.name}：</span>
            <a href={`tel:${resource.phone}`}>{resource.phone}</a>
          </li>
        ))}
      </ul>
      <p className="crisis-note">如果此刻有立即危险，请拨打 120 或前往最近的急诊。</p>
    </aside>
  )
}

export default CrisisAlert
