import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Modal } from '@/components/ui/dialog'
import { Input } from '@/components/ui/form'
import { useExperiments, useProjects } from '@/hooks/queries'
import { ALL_NAV } from './nav'
export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const [q, setQ] = useState('')
  const nav = useNavigate()
  const { data: projects = [] } = useProjects()
  const { data: exps = [] } = useExperiments()
  useEffect(() => { if (!open) setQ('') }, [open])
  const items = useMemo(() => {
    const all = [...ALL_NAV.map((n) => ({ label: n.label, group: 'Pages', to: n.to })), ...projects.map((p) => ({ label: p.name, group: 'Projects', to: `/projects/${p.id}` })), ...exps.map((e) => ({ label: e.name, group: 'Experiments', to: `/experiments/${e.id}` }))]
    return all.filter((i) => i.label.toLowerCase().includes(q.toLowerCase())).slice(0, 12)
  }, [q, projects, exps])
  const go = (to: string) => { onOpenChange(false); nav(to) }
  return (
    <Modal open={open} onOpenChange={onOpenChange} title="Search" description="Jump to a page, project or experiment">
      <Input autoFocus aria-label="Search EvalGuard" placeholder="Search pages, projects, experiments..." value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && items[0] && go(items[0].to)} />
      <ul className="mt-3 max-h-72 space-y-0.5 overflow-y-auto">
        {items.map((i) => (<li key={i.group + i.to}><button type="button" onClick={() => go(i.to)} className="flex w-full items-center justify-between rounded px-2.5 py-1.5 text-left text-sm hover:bg-elevated"><span className="truncate">{i.label}</span><span className="text-xs text-muted">{i.group}</span></button></li>))}
        {items.length === 0 && <li className="px-2 py-4 text-center text-sm text-muted">No matches.</li>}
      </ul>
    </Modal>
  )
}
