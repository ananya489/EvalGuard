import * as D from '@radix-ui/react-dialog'
import { X } from 'lucide-react'
import type { ReactNode } from 'react'
import { cn } from '@/lib/cn'
interface Props { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: string; children: ReactNode; footer?: ReactNode; wide?: boolean; side?: boolean }
export function Modal({ open, onOpenChange, title, description, children, footer, wide, side }: Props) {
  return (
    <D.Root open={open} onOpenChange={onOpenChange}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/60" />
        <D.Content className={cn('fixed z-50 flex flex-col border bg-surface shadow-2xl', side ? 'right-0 top-0 h-full w-full max-w-2xl' : cn('left-1/2 top-1/2 max-h-[90vh] w-[calc(100%-2rem)] -translate-x-1/2 -translate-y-1/2 rounded-lg', wide ? 'max-w-3xl' : 'max-w-lg'))}>
          <div className="flex items-start justify-between gap-3 border-b px-5 py-3.5">
            <div><D.Title className="text-sm font-semibold">{title}</D.Title>
              <D.Description className={description ? 'mt-0.5 text-xs text-muted' : 'sr-only'}>{description ?? title}</D.Description></div>
            <D.Close className="rounded p-1 text-muted hover:bg-elevated" aria-label="Close"><X className="h-4 w-4" /></D.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto p-5">{children}</div>
          {footer && <div className="flex justify-end gap-2 border-t px-5 py-3">{footer}</div>}
        </D.Content>
      </D.Portal>
    </D.Root>
  )
}
