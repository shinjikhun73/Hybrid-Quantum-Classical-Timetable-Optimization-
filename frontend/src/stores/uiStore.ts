import { create } from 'zustand'
interface UiState {
  collapsed: boolean
  mobileOpen: boolean
  /** Number of GAS/QAOA background jobs this tab is waiting on; the Topbar shows "busy" instead of "offline". */
  quantumJobsRunning: number
  toggleCollapsed: () => void
  setMobileOpen: (v: boolean) => void
  quantumJobStarted: () => void
  quantumJobFinished: () => void
}
export const useUiStore = create<UiState>((set) => ({
  collapsed: false,
  mobileOpen: false,
  quantumJobsRunning: 0,
  toggleCollapsed: () => set((s) => ({ collapsed: !s.collapsed })),
  setMobileOpen: (mobileOpen) => set({ mobileOpen }),
  quantumJobStarted: () => set((s) => ({ quantumJobsRunning: s.quantumJobsRunning + 1 })),
  quantumJobFinished: () => set((s) => ({ quantumJobsRunning: Math.max(0, s.quantumJobsRunning - 1) })),
}))
