export interface SkeletonProps {
  height?: string
  width?: string
  className?: string
}

export function Skeleton({ height = '1rem', width = '100%', className = '' }: SkeletonProps) {
  return (
    <div
      className={`mc-skeleton ${className}`.trim()}
      style={{ height, width }}
      aria-hidden="true"
    />
  )
}
