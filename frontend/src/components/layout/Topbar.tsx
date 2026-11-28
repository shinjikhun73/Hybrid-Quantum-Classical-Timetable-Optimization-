import { Link, useLocation } from 'react-router-dom'
import { Bell, ChevronRight, Menu } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { navItems } from '@/lib/navigation'
import { getHealth } from '@/services/configurationService'
import { useUiStore } from '@/stores/uiStore'
import { cn } from '@/lib/utils'
import { useSettingsStore } from '@/stores/settingsStore'

export default function Topbar() {
  const { pathname } = useLocation()
  const projectName = useSettingsStore((s) => s.projectName)
  const setMobileOpen = useUiStore((s) => s.setMobileOpen)
  const current = navItems.find((n) => (n.path === '/' ? pathname === '/' : pathname.startsWith(n.path))) ?? navItems[0]
  const { data: health, isError } = useQuery({ queryKey: ['health'], queryFn: getHealth, retry: false })
  const status = isError ? { label: 'Backend offline', color: 'bg-danger' } : health?.mode === 'mock' ? { label: 'Mock-data mode', color: 'bg-warning' } : { label: 'Backend connected', color: 'bg-success' }

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-white/90 px-4 backdrop-blur sm:px-6">
      <button aria-label="Open menu" className="rounded-lg p-2 text-muted hover:bg-surface lg:hidden" onClick={() => setMobileOpen(true)}>
        <Menu className="size-5" />
      </button>
      <div className="min-w-0 flex-1">
        <nav aria-label="Breadcrumb" className="hidden items-center gap-1 whitespace-nowrap text-xs text-muted sm:flex">
          <Link to="/" className="hover:text-ink whitespace-nowrap">Quantum Scheduler</Link>
          <ChevronRight className="size-3" />
          <span className="text-ink">{current.label}</span>
        </nav>
        <h1 className="truncate text-base font-semibold leading-tight sm:text-lg">{current.label}</h1>
      </div>
      <div className="hidden items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs md:flex">
        <span className="text-muted">Project</span>
        <span className="max-w-[220px] truncate font-medium">{projectName}</span>
      </div>
      <div className="flex items-center gap-2 rounded-full border border-line px-3 py-1.5 text-xs font-medium" title="Data source status">
        <span className={cn('size-2 rounded-full', status.color)} />
        <span className="hidden sm:inline">{status.label}</span>
      </div>
      <div className="relative rounded-lg p-2 text-muted" title="No new notifications">
        <Bell className="size-5" />
      </div>
      <div className="grid size-9 place-items-center rounded-full bg-primary-soft text-xs font-semibold text-primary" title="Profile placeholder">GT</div>
    </header>
  )
}
