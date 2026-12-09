import { Bell, HelpCircle, Menu as MenuIcon, Plus, Search } from 'lucide-react'
import { REAL_MODE } from '@/components/common/ModeNotice'
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Modal } from '@/components/ui/dialog'
import { Select } from '@/components/ui/form'
import { Menu, MenuItem } from '@/components/ui/menu'
import { useActivity, useDatasets, useExperiments, useProjects } from '@/hooks/queries'
import { useUi } from '@/stores/ui'
import { fmtDateTime } from '@/utils/format'
import { CommandPalette } from './CommandPalette'
import { ALL_NAV } from './nav'

function Breadcrumbs() {
  const { pathname } = useLocation()
  const { data: projects } = useProjects(), { data: datasets } = useDatasets(), { data: exps } = useExperiments()
  const parts = pathname.split('/').filter(Boolean)
  const label = (seg: string, i: number): string => {
    const root = parts[0]
    if (i === 0) return ALL_NAV.find((n) => n.to === `/${seg}`)?.label ?? seg
    if (seg === 'new') return 'New'
    if (seg === 'live') return 'Live execution'
    if (root === 'projects') return projects?.find((p) => p.id === seg)?.name ?? seg
    if (root === 'datasets') return datasets?.find((d) => d.id === seg)?.name ?? seg
    if (root === 'experiments') return exps?.find((e) => e.id === seg)?.name ?? seg
    return seg
  }
  return (
    <nav aria-label="Breadcrumb" className="min-w-0"><ol className="flex items-center gap-1.5 text-sm">
      {parts.map((p, i) => { const to = '/' + parts.slice(0, i + 1).join('/'); const last = i === parts.length - 1
        return (<li key={to} className="flex min-w-0 items-center gap-1.5">{i > 0 && <span className="text-muted">/</span>}{last ? <span aria-current="page" className="truncate font-medium">{label(p, i)}</span> : <Link to={to} className="truncate text-muted hover:text-fg">{label(p, i)}</Link>}</li>) })}
    </ol></nav>
  )
}
const ACTIONS: Record<string, { label: string; to: string }> = {
  '/projects': { label: 'New project', to: '/projects?new=1' }, '/datasets': { label: 'Upload dataset', to: '/datasets/new' }, '/models': { label: 'Add model', to: '/models?new=1' },
  '/quality-gates': { label: 'New rule', to: '/quality-gates?new=1' },
}
export function Header({ onMenu }: { onMenu: () => void }) {
  const [search, setSearch] = useState(false), [help, setHelp] = useState(false)
  const { pathname } = useLocation()
  const nav = useNavigate()
  const { projectId, setProjectId } = useUi()
  const { data: projects = [] } = useProjects()
  const { data: activity = [] } = useActivity()
  const alerts = activity.filter((a) => a.severity !== 'info').slice(0, 5)
  const action = ACTIONS['/' + pathname.split('/')[1]] ?? { label: 'New experiment', to: '/experiments/new' }
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b bg-surface px-3 sm:px-5">
      <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open navigation" onClick={onMenu}><MenuIcon className="h-4 w-4" /></Button>
      <Breadcrumbs />
      <div className="ml-auto flex items-center gap-2">
        <Select aria-label="Current project" className="hidden w-48 md:block" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
          <option value="all">All projects</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </Select>
        {/* Always show which data source is in use, so mock mode is never mistaken for a broken backend. */}
        <Badge tone={REAL_MODE ? 'success' : 'warning'} title={REAL_MODE ? 'Connected to the EvalGuard API' : 'Sample data in the browser. Run "npm run dev:real" to use the backend.'}>{REAL_MODE ? 'Live API' : 'Mock data'}</Badge>
        <Button variant="outline" size="sm" onClick={() => setSearch(true)} aria-label="Search"><Search className="h-3.5 w-3.5" /><span className="hidden sm:inline text-muted">Search</span></Button>
        <Menu label="Notifications" trigger={<span className="relative p-2"><Bell className="h-4 w-4" />{alerts.length > 0 && <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-danger" />}</span>}>
          {(close) => (<div className="w-72"><div className="px-2.5 py-1.5 text-xs font-semibold">Recent alerts</div>{alerts.length === 0 && <div className="px-2.5 py-3 text-sm text-muted">No alerts.</div>}
            {alerts.map((a) => <MenuItem key={a.id} onClick={() => { close(); nav('/activity') }}><span className="min-w-0"><span className="block truncate text-xs">{a.description}</span><span className="text-[10px] text-muted">{fmtDateTime(a.timestamp)}</span></span></MenuItem>)}</div>)}
        </Menu>
        <Button variant="ghost" size="icon" aria-label="Help" onClick={() => setHelp(true)}><HelpCircle className="h-4 w-4" /></Button>
        <Menu label="User menu" trigger={<span className="flex h-7 w-7 items-center justify-center rounded-full bg-primary/20 text-[10px] font-semibold text-primary">AR</span>}>
          {(close) => (<><div className="px-2.5 py-1.5 text-xs"><div className="font-medium">Ananya Rajput</div><div className="text-muted">ananyarajput@example.com</div></div><MenuItem onClick={() => { close(); nav('/settings') }}>Settings</MenuItem><MenuItem disabled>Sign out (auth not implemented)</MenuItem></>)}
        </Menu>
        <Button variant="primary" size="sm" onClick={() => nav(action.to)}><Plus className="h-3.5 w-3.5" /><span className="hidden sm:inline">{action.label}</span></Button>
      </div>
      <CommandPalette open={search} onOpenChange={setSearch} />
      <Modal open={help} onOpenChange={setHelp} title="Help & documentation" description="EvalGuard frontend (mock mode)" footer={<Button onClick={() => setHelp(false)}>Close</Button>}>
        <div className="space-y-3 text-sm text-muted">{REAL_MODE ? <p>This build is connected to the EvalGuard API. Experiments run on background workers against <b className="text-fg">real models</b>, and regressions and quality gates are evaluated by the backend.</p> : <p>This build runs entirely in the browser with deterministic mock data. Evaluation runs are <b className="text-fg">simulated</b>; no real LLM requests are made.</p>}
          <p>Create projects, upload datasets (CSV/JSON), register models, configure experiments and watch a simulated run. Documentation links will point at the backend docs once available.</p></div>
      </Modal>
    </header>
  )
}
