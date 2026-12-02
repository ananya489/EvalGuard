import type { ReactNode } from 'react'
export const PageHeader = ({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) => (
  <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
    <div><h1 className="text-lg font-semibold tracking-tight">{title}</h1>{description && <p className="mt-0.5 max-w-2xl text-sm text-muted">{description}</p>}</div>
    {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
  </div>
)
