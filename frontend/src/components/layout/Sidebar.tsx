import { ChevronsLeft, ChevronsRight, Moon, Shield, Sun, ChevronsUpDown } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { Menu, MenuItem } from '@/components/ui/menu'
import { cn } from '@/lib/cn'
import { useUi } from '@/stores/ui'
import { NAV } from './nav'
export function Sidebar({ mobile = false, onNavigate }: { mobile?: boolean; onNavigate?: () => void }) {
  const { collapsed: c0, toggleCollapsed, theme, setTheme } = useUi()
  const collapsed = c0 && !mobile
  return (
    <aside aria-label="Primary" className={cn('flex h-full flex-col border-r bg-surface transition-[width]', collapsed ? 'w-14' : 'w-60')}>
      <div className="flex h-14 items-center gap-2 border-b px-3.5">
        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md bg-primary text-primary-fg"><Shield className="h-4 w-4" aria-hidden /></span>
        {!collapsed && <span className="text-sm font-semibold tracking-tight">EvalGuard</span>}
      </div>
      {!collapsed && (
        <div className="border-b p-2">
          <Menu align="left" label="Switch workspace" trigger={<span className="flex w-full items-center justify-between gap-2 px-2 py-1.5 text-left"><span className="min-w-0"><span className="block truncate text-xs font-medium">Acme AI Platform</span><span className="block text-[10px] text-muted">Workspace</span></span><ChevronsUpDown className="h-3.5 w-3.5 text-muted" aria-hidden /></span>}>
            {(close) => (<><MenuItem onClick={close}>Acme AI Platform</MenuItem><MenuItem disabled>Add workspace (backend required)</MenuItem></>)}
          </Menu>
        </div>
      )}
      <nav className="flex-1 space-y-4 overflow-y-auto p-2">
        {NAV.map((s) => (
          <div key={s.section}>
            {!collapsed && <div className="mb-1 px-2 text-[10px] font-semibold uppercase tracking-wider text-muted">{s.section}</div>}
            {s.items.map((i) => (
              <NavLink key={i.to} to={i.to} onClick={onNavigate} title={collapsed ? i.label : undefined} className={({ isActive }) => cn('flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-muted hover:bg-elevated hover:text-fg', isActive && 'bg-primary/10 font-medium text-primary hover:bg-primary/10 hover:text-primary', collapsed && 'justify-center')}>
                <i.icon className="h-4 w-4 shrink-0" aria-hidden />{!collapsed && i.label}{collapsed && <span className="sr-only">{i.label}</span>}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="space-y-1 border-t p-2">
        <button type="button" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} className={cn('flex w-full items-center gap-2.5 rounded-md px-2 py-1.5 text-sm text-muted hover:bg-elevated hover:text-fg', collapsed && 'justify-center')} aria-label="Toggle theme">
          {theme === 'dark' ? <Sun className="h-4 w-4" aria-hidden /> : <Moon className="h-4 w-4" aria-hidden />}{!collapsed && (theme === 'dark' ? 'Light theme' : 'Dark theme')}
        </button>
        <div className={cn('flex items-center gap-2 rounded-md px-2 py-1.5', collapsed && 'justify-center')}>
          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary/20 text-[10px] font-semibold text-primary">AR</span>
          {!collapsed && <span className="min-w-0 text-xs"><span className="block truncate font-medium">Ananya Rajput</span><span className="block truncate text-muted">ML Engineer</span></span>}
        </div>
        {!mobile && <button type="button" onClick={toggleCollapsed} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} className="flex w-full items-center justify-center rounded-md py-1.5 text-muted hover:bg-elevated">{collapsed ? <ChevronsRight className="h-4 w-4" /> : <ChevronsLeft className="h-4 w-4" />}</button>}
      </div>
    </aside>
  )
}
