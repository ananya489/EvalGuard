import { cn } from '@/lib/cn'
export const Skeleton = ({ className }: { className?: string }) => <div aria-hidden className={cn('animate-pulse rounded bg-elevated', className)} />
export function Progress({ value, tone = 'primary', className }: { value: number; tone?: 'primary' | 'success' | 'danger' | 'warning'; className?: string }) {
  const v = Math.max(0, Math.min(1, value))
  return (
    <div role="progressbar" aria-valuenow={Math.round(v * 100)} aria-valuemin={0} aria-valuemax={100} className={cn('h-1.5 w-full overflow-hidden rounded-full bg-elevated', className)}>
      <div className={cn('h-full rounded-full transition-all duration-500', { primary: 'bg-primary', success: 'bg-success', danger: 'bg-danger', warning: 'bg-warning' }[tone])} style={{ width: `${v * 100}%` }} />
    </div>
  )
}
