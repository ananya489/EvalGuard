import { AlertTriangle, Inbox } from 'lucide-react'
import type { ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/misc'
export const EmptyState = ({ title, description, action }: { title: string; description?: string; action?: ReactNode }) => (
  <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed px-6 py-12 text-center">
    <Inbox className="h-6 w-6 text-muted" aria-hidden /><div className="font-medium">{title}</div>
    {description && <p className="max-w-sm text-sm text-muted">{description}</p>}{action}
  </div>
)
export const ErrorState = ({ message, onRetry }: { message?: string; onRetry?: () => void }) => (
  <div role="alert" className="flex flex-col items-center gap-2 rounded-lg border border-danger/30 bg-danger/5 px-6 py-10 text-center">
    <AlertTriangle className="h-6 w-6 text-danger" aria-hidden /><div className="font-medium">Something went wrong</div>
    <p className="text-sm text-muted">{message ?? 'Failed to load data.'}</p>{onRetry && <Button size="sm" onClick={onRetry}>Retry</Button>}
  </div>
)
export const PageSkeleton = () => (
  <div className="space-y-4" aria-busy="true" aria-label="Loading">
    <Skeleton className="h-8 w-56" /><div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}</div><Skeleton className="h-64" />
  </div>
)
export function QueryState({ isLoading, error, refetch, children }: { isLoading: boolean; error: unknown; refetch?: () => void; children: ReactNode }) {
  if (isLoading) return <PageSkeleton />
  if (error) return <ErrorState message={(error as Error).message} onRetry={refetch} />
  return <>{children}</>
}
