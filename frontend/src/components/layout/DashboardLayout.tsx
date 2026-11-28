import { Outlet } from 'react-router-dom'
import Sidebar from './Sidebar'
import Topbar from './Topbar'
import ErrorBoundary from '@/components/shared/ErrorBoundary'
import { useLocation } from 'react-router-dom'

export default function DashboardLayout() {
  const { pathname } = useLocation()
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar />
        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl"><ErrorBoundary key={pathname}><Outlet /></ErrorBoundary></div>
        </main>
      </div>
    </div>
  )
}
