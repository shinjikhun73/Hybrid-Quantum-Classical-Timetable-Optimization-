import { create } from 'zustand'
import { useSettingsStore } from './settingsStore'
import type { AlgorithmKey, GeneratorRun } from '@/types'
import type { GeneratorAlgorithmChoice } from './settingsStore'

export type AlgorithmChoice = GeneratorAlgorithmChoice
interface GeneratorState {
  algorithm: AlgorithmChoice
  iterations: number | null
  shots: number
  simulator: string
  cxError: number
  readoutError: number
  runs: Partial<Record<AlgorithmKey, GeneratorRun>>
  activeKey: AlgorithmKey | null
  selected: number
  setAlgorithm: (a: AlgorithmChoice) => void
  setIterations: (n: number | null) => void
  setShots: (n: number) => void
  setSimulator: (s: string) => void
  setCxError: (p: number) => void
  setReadoutError: (p: number) => void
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
  simulator: initial.defaultSimulator || 'aer_simulator',
  cxError: 1e-3,
  readoutError: 0.01,
  runs: {},
  activeKey: null,
  selected: 0,
  setAlgorithm: (algorithm) => set({ algorithm }),
  setIterations: (iterations) => set({ iterations }),
  setShots: (shots) => set({ shots }),
  setSimulator: (simulator) => set({ simulator }),
  setCxError: (cxError) => set({ cxError }),
  setReadoutError: (readoutError) => set({ readoutError }),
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
