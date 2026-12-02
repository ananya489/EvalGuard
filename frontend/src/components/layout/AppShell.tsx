import { Suspense, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { ErrorBoundary } from '@/components/common/ErrorBoundary'
import { PageSkeleton } from '@/components/common/states'
import { Header } from './Header'
import { Sidebar } from './Sidebar'
import { Toaster } from './Toaster'
export function AppShell() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  return (
    <div className="flex h-screen overflow-hidden">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-2">Skip to content</a>
      <div className="hidden lg:block"><Sidebar /></div>
      {open && (<div className="fixed inset-0 z-40 lg:hidden"><div className="absolute inset-0 bg-black/60" onClick={() => setOpen(false)} /><div className="relative h-full w-60"><Sidebar mobile onNavigate={() => setOpen(false)} /></div></div>)}
      <div className="flex min-w-0 flex-1 flex-col">
        <Header onMenu={() => setOpen(true)} />
        <main id="main" className="flex-1 overflow-y-auto p-4 sm:p-6"><div className="mx-auto max-w-7xl"><ErrorBoundary key={pathname}><Suspense fallback={<PageSkeleton />}><Outlet /></Suspense></ErrorBoundary></div></main>
      </div>
      <Toaster />
    </div>
  )
}
