import { CheckCircle2, Info, XCircle, X } from 'lucide-react'
import { useToast } from '@/stores/toast'
export function Toaster() {
  const { toasts, dismiss } = useToast()
  const icon = { success: <CheckCircle2 className="h-4 w-4 text-success" />, error: <XCircle className="h-4 w-4 text-danger" />, info: <Info className="h-4 w-4 text-primary" /> }
  return (
    <div aria-live="polite" className="fixed bottom-4 right-4 z-[60] flex w-80 flex-col gap-2">
      {toasts.map((t) => (<div key={t.id} role="status" className="flex items-start gap-2 rounded-md border bg-surface p-3 text-sm shadow-xl">{icon[t.tone]}<span className="flex-1">{t.title}</span><button type="button" aria-label="Dismiss" onClick={() => dismiss(t.id)}><X className="h-3.5 w-3.5 text-muted" /></button></div>))}
    </div>
  )
}
