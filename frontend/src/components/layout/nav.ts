import { Activity, BarChart3, Boxes, Cpu, Database, FlaskConical, FolderKanban, GitCompare, LayoutDashboard, Settings, ShieldCheck, TrendingDown, type LucideIcon } from 'lucide-react'
export interface NavItem { to: string; label: string; icon: LucideIcon }
export const NAV: { section: string; items: NavItem[] }[] = [
  { section: 'Workspace', items: [{ to: '/overview', label: 'Overview', icon: LayoutDashboard }, { to: '/projects', label: 'Projects', icon: FolderKanban }] },
  { section: 'Evaluation', items: [{ to: '/datasets', label: 'Datasets', icon: Database }, { to: '/models', label: 'Model Registry', icon: Cpu }, { to: '/experiments', label: 'Experiments', icon: FlaskConical }, { to: '/comparison', label: 'Comparison', icon: GitCompare }] },
  { section: 'Quality Assurance', items: [{ to: '/regressions', label: 'Regression Testing', icon: TrendingDown }, { to: '/quality-gates', label: 'Quality Gates', icon: ShieldCheck }] },
  { section: 'System', items: [{ to: '/activity', label: 'Activity & Logs', icon: Activity }, { to: '/settings', label: 'Settings', icon: Settings }] },
]
export const ALL_NAV = NAV.flatMap((s) => s.items)
export { BarChart3, Boxes }
