import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { AlgorithmKey } from '@/types'

export type GeneratorAlgorithmChoice = Exclude<AlgorithmKey, 'backtracking' | 'grover'> | 'all'

export interface SettingsState {
  projectName: string
  defaultAlgorithm: GeneratorAlgorithmChoice
  defaultShots: number
  defaultSimulator: string
  update: (patch: Partial<Omit<SettingsState, 'update' | 'reset'>>) => void
  reset: () => void
}
const defaults = { projectName: 'Timetable Optimization · Group 04', defaultAlgorithm: 'branch-and-bound' as const, defaultShots: 1024, defaultSimulator: '' }

function isGeneratorAlgorithmChoice(value: unknown): value is GeneratorAlgorithmChoice {
  return value === 'brute-force' || value === 'branch-and-bound' || value === 'gas' || value === 'qaoa' || value === 'all'
}

export const useSettingsStore = create<SettingsState>()(
  persist(
    (set) => ({ ...defaults, update: (patch) => set(patch), reset: () => set(defaults) }),
    {
      name: 'quantum-scheduler-settings',
      merge: (persistedState, currentState) => {
        const persisted = typeof persistedState === 'object' && persistedState !== null
          ? persistedState as Partial<SettingsState>
          : {}
        return {
          ...currentState,
          projectName: typeof persisted.projectName === 'string' ? persisted.projectName : currentState.projectName,
          defaultAlgorithm: isGeneratorAlgorithmChoice(persisted.defaultAlgorithm)
            ? persisted.defaultAlgorithm
            : currentState.defaultAlgorithm,
          defaultShots: typeof persisted.defaultShots === 'number' ? persisted.defaultShots : currentState.defaultShots,
          defaultSimulator: typeof persisted.defaultSimulator === 'string' ? persisted.defaultSimulator : currentState.defaultSimulator,
        }
      },
    },
  ),
)
