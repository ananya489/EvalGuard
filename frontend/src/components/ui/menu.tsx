import { useEffect, useRef, useState, type ReactNode } from 'react'
import { cn } from '@/lib/cn'
export function Menu({ trigger, children, align = 'right', label }: { trigger: ReactNode; children: (close: () => void) => ReactNode; align?: 'left' | 'right'; label: string }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const click = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false) }
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', click); document.addEventListener('keydown', key)
    return () => { document.removeEventListener('mousedown', click); document.removeEventListener('keydown', key) }
  }, [open])
  return (
    <div ref={ref} className="relative">
      <button type="button" aria-label={label} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)} className="flex items-center rounded-md hover:bg-elevated">{trigger}</button>
      {open && <div role="menu" className={cn('absolute z-40 mt-1 min-w-[200px] rounded-md border bg-surface p-1 shadow-xl', align === 'right' ? 'right-0' : 'left-0')}>{children(() => setOpen(false))}</div>}
    </div>
  )
}
export const MenuItem = ({ className, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement>) => (
  <button type="button" role="menuitem" className={cn('flex w-full items-center gap-2 rounded px-2.5 py-1.5 text-left text-sm hover:bg-elevated disabled:opacity-50', className)} {...p} />
)
