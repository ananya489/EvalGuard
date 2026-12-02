import type { LucideIcon } from 'lucide-react'
import { Card } from '@/components/ui/card'
import { cn } from '@/lib/cn'
export function KpiCard({ icon: Icon, label, value, hint, tone = 'primary' }: { icon: LucideIcon; label: string; value: string; hint?: string; tone?: 'primary' | 'success' | 'danger' | 'warning' }) {
  const t = { primary: 'text-primary bg-primary/10', success: 'text-success bg-success/10', danger: 'text-danger bg-danger/10', warning: 'text-warning bg-warning/10' }[tone]
  return (
    <Card className="p-4">
      <div className="flex items-center justify-between"><span className="text-xs font-medium text-muted">{label}</span><span className={cn('rounded-md p-1.5', t)}><Icon className="h-4 w-4" aria-hidden /></span></div>
      <div className="mt-2 text-2xl font-semibold tabular-nums">{value}</div>
      {hint && <div className="mt-1 text-xs text-muted">{hint}</div>}
    </Card>
  )
}
