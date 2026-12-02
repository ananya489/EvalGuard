import type { HTMLAttributes } from 'react'
import { cn } from '@/lib/cn'
export type Tone = 'neutral' | 'success' | 'danger' | 'warning' | 'primary'
const tones: Record<Tone, string> = {
  neutral: 'bg-elevated text-muted border-border', success: 'bg-success/10 text-success border-success/30',
  danger: 'bg-danger/10 text-danger border-danger/30', warning: 'bg-warning/10 text-warning border-warning/30', primary: 'bg-primary/10 text-primary border-primary/30',
}
export const Badge = ({ tone = 'neutral', className, ...p }: HTMLAttributes<HTMLSpanElement> & { tone?: Tone }) => (
  <span className={cn('inline-flex items-center gap-1 whitespace-nowrap rounded border px-1.5 py-0.5 text-xs font-medium', tones[tone], className)} {...p} />
)
