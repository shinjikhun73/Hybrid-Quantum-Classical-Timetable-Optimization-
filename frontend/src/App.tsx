import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import DashboardLayout from '@/components/layout/DashboardLayout'
import Dashboard from '@/pages/Dashboard'
import Settings from '@/pages/Settings'
import NotFound from '@/pages/NotFound'
import Configuration from '@/pages/Configuration'
import Analytics from '@/pages/Analytics'
import AlgorithmComparison from '@/pages/AlgorithmComparison'
import QuantumSolver from '@/pages/QuantumSolver'
import TimetableGenerator from '@/pages/TimetableGenerator'
import Toaster from '@/components/shared/Toaster'

const queryClient = new QueryClient()

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<DashboardLayout />}>
            <Route index element={<Dashboard />} />
            <Route path="configuration" element={<Configuration />} />
            <Route path="generator" element={<TimetableGenerator />} />
            <Route path="quantum" element={<QuantumSolver />} />
            <Route path="comparison" element={<AlgorithmComparison />} />
            <Route path="analytics" element={<Analytics />} />
            <Route path="settings" element={<Settings />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </BrowserRouter>
      <Toaster />
    </QueryClientProvider>
  )
}
