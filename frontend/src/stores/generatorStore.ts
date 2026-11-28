import { create } from 'zustand'
import { USE_MOCK } from '@/services/api'
import { useSettingsStore } from './settingsStore'
import type { AlgorithmKey, GeneratorRun } from '@/types'

export type AlgorithmChoice = AlgorithmKey | 'all'
interface GeneratorState {
  algorithm: AlgorithmChoice
  iterations: number | null
  shots: number
  simulator: string
  runs: Partial<Record<AlgorithmKey, GeneratorRun>>
  activeKey: AlgorithmKey | null
  selected: number
  setAlgorithm: (a: AlgorithmChoice) => void
  setIterations: (n: number | null) => void
  setShots: (n: number) => void
  setSimulator: (s: string) => void
  putRun: (run: GeneratorRun) => void
  removeRun: (k: AlgorithmKey) => void
  setRuns: (runs: GeneratorRun[]) => void
  setActive: (k: AlgorithmKey) => void
  select: (i: number) => void
  clear: () => void
}
const initial = useSettingsStore.getState()
export const useGeneratorStore = create<GeneratorState>((set) => ({
  algorithm: initial.defaultAlgorithm,
  iterations: null,
  shots: initial.defaultShots,
  simulator: initial.defaultSimulator || (USE_MOCK ? 'local' : 'aer_simulator'),
  runs: {},
  activeKey: null,
  selected: 0,
  setAlgorithm: (algorithm) => set({ algorithm }),
  setIterations: (iterations) => set({ iterations }),
  setShots: (shots) => set({ shots }),
  setSimulator: (simulator) => set({ simulator }),
  putRun: (run) => set((s) => ({ runs: { ...s.runs, [run.algorithm]: run }, activeKey: s.activeKey ?? run.algorithm })),
  removeRun: (k) => set((s) => {
    const runs = { ...s.runs }
    delete runs[k]
    return { runs, activeKey: s.activeKey === k ? (Object.keys(runs)[0] as AlgorithmKey | undefined) ?? null : s.activeKey, selected: 0 }
  }),
  setRuns: (list) => set((s) => {
    const runs = { ...(list.length > 1 || s.algorithm === 'all' ? {} : s.runs) }
    list.forEach((r) => { runs[r.algorithm] = r })
    return { runs, activeKey: list[0]?.algorithm ?? s.activeKey, selected: 0 }
  }),
  setActive: (activeKey) => set({ activeKey, selected: 0 }),
  select: (selected) => set({ selected }),
  clear: () => set({ runs: {}, activeKey: null, selected: 0 }),
}))
