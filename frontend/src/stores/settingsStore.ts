import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { AlgorithmKey } from '@/types'

export interface SettingsState {
  projectName: string
  defaultAlgorithm: AlgorithmKey | 'all'
  defaultShots: number
  defaultSimulator: string
  update: (patch: Partial<Omit<SettingsState, 'update' | 'reset'>>) => void
  reset: () => void
}
const defaults = { projectName: 'Timetable Optimization · Group 04', defaultAlgorithm: 'backtracking' as const, defaultShots: 1024, defaultSimulator: '' }

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({ ...defaults, update: (patch) => set(patch), reset: () => set(defaults) }),
    { name: 'quantum-scheduler-settings' },
  ),
)
