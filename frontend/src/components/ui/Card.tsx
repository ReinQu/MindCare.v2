import type { HTMLAttributes } from 'react'

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  variant?: 'default' | 'alt'
}

export function Card({ variant = 'default', className = '', ...props }: CardProps) {
  const variantClass = variant === 'alt' ? 'mc-card--alt' : ''
  return <div className={`mc-card ${variantClass} ${className}`.trim()} {...props} />
}
