import type { HTMLAttributes } from 'react'

export type BadgeTone = 'neutral' | 'accent' | 'warm' | 'danger'

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone
}

export function Badge({ tone = 'neutral', className = '', ...props }: BadgeProps) {
  const toneClass = tone === 'neutral' ? '' : `mc-badge--${tone}`
  return <span className={`mc-badge ${toneClass} ${className}`.trim()} {...props} />
}
