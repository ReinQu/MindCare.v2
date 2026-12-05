import type { ReactNode } from 'react'

export interface PageHeaderProps {
  eyebrow?: string
  title: string
  description?: string
  actions?: ReactNode
}

export function PageHeader({ eyebrow, title, description, actions }: PageHeaderProps) {
  return (
    <header className="mc-page-header">
      <div>
        {eyebrow && <p className="mc-page-header-eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {description && <p className="mc-page-header-desc">{description}</p>}
      </div>
      {actions && <div className="no-print">{actions}</div>}
    </header>
  )
}
