import { Check } from 'lucide-react'
import { cn } from '@/lib/cn'
export function Stepper({ steps, current }: { steps: string[]; current: number }) {
  return (
    <ol className="mb-5 flex flex-wrap gap-x-4 gap-y-2" aria-label="Progress">
      {steps.map((s, i) => (
        <li key={s} aria-current={i === current ? 'step' : undefined} className={cn('flex items-center gap-2 text-xs', i === current ? 'font-semibold text-fg' : 'text-muted')}>
          <span className={cn('flex h-5 w-5 items-center justify-center rounded-full border text-[10px]', i < current && 'border-success bg-success text-white', i === current && 'border-primary bg-primary text-primary-fg')}>{i < current ? <Check className="h-3 w-3" aria-hidden /> : i + 1}</span>{s}
        </li>
      ))}
    </ol>
  )
}
