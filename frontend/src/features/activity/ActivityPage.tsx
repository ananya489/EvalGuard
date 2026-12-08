import { ChevronDown, ChevronRight, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { PageHeader } from '@/components/common/PageHeader'
import { PreviewBanner } from '@/components/common/ModeNotice'
import { EmptyState, QueryState } from '@/components/common/states'
import { StatusBadge } from '@/components/common/badges'
import { JsonViewer } from '@/components/common/viewers'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input, Select } from '@/components/ui/form'
import { useActivity } from '@/hooks/queries'
import { fmtDateTime, titleCase } from '@/utils/format'

const TYPES = ['dataset', 'model', 'experiment', 'worker', 'evaluation', 'request', 'regression']
export default function ActivityPage() {
  const act = useActivity()
  const [q, setQ] = useState(''), [type, setType] = useState('all'), [sev, setSev] = useState('all'), [open, setOpen] = useState<string>(), [n, setN] = useState(25)
  const rows = useMemo(() => (act.data ?? []).filter((a) => (type === 'all' || a.type === type) && (sev === 'all' || a.severity === sev) && (a.description + a.resource).toLowerCase().includes(q.toLowerCase())), [act.data, q, type, sev])
  return (
    <>
      <PageHeader title="Activity & Logs" description="Dataset, model, experiment, worker and regression events." />
      <PreviewBanner feature="The activity feed" module="Module 11" />
      <QueryState isLoading={act.isLoading} error={act.error} refetch={() => void act.refetch()}>
        <div className="mb-3 flex flex-wrap gap-2"><div className="relative w-full max-w-xs"><Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted" aria-hidden /><Input aria-label="Search events" className="pl-8" placeholder="Search events..." value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <Select aria-label="Event type" className="w-40" value={type} onChange={(e) => setType(e.target.value)}><option value="all">All types</option>{TYPES.map((t) => <option key={t} value={t}>{titleCase(t)}</option>)}</Select>
          <Select aria-label="Severity" className="w-36" value={sev} onChange={(e) => setSev(e.target.value)}><option value="all">All severities</option><option value="info">Info</option><option value="warning">Warning</option><option value="error">Error</option></Select></div>
        {rows.length === 0 ? <EmptyState title="No events match" /> : (<Card><ul className="divide-y">
          {rows.slice(0, n).map((a) => (<li key={a.id}><button type="button" aria-expanded={open === a.id} onClick={() => setOpen(open === a.id ? undefined : a.id)} className="flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-elevated/50">
            {open === a.id ? <ChevronDown className="mt-0.5 h-4 w-4 shrink-0 text-muted" /> : <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-muted" />}
            <span className="min-w-0 flex-1"><span className="block text-sm">{a.description}</span><span className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted"><span>{fmtDateTime(a.timestamp)}</span><Badge>{titleCase(a.type)}</Badge><StatusBadge status={a.severity} /><code className="font-mono">{a.resource}</code></span></span></button>
            {open === a.id && <div className="px-11 pb-3"><JsonViewer data={{ id: a.id, timestamp: a.timestamp, type: a.type, severity: a.severity, resource: a.resource, ...a.details }} /></div>}</li>))}</ul></Card>)}
        {rows.length > n && <div className="mt-3 text-center"><Button onClick={() => setN(n + 25)}>Show more</Button></div>}
      </QueryState>
    </>
  )
}
