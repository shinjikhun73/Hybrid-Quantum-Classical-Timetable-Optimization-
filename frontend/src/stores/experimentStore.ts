import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { isQuantum } from '@/lib/algorithms'
import { searchSpaceSize } from '@/lib/scheduling'
import type { Experiment, GeneratorRun, ProblemConfiguration } from '@/types'

interface ExperimentState {
  /** Experiments produced by real runs (local computation or backend). Never contains demo data. */
  experiments: Experiment[]
  counter: number
  record: (cfg: ProblemConfiguration, runs: GeneratorRun[], label: string) => Experiment
  clear: () => void
}
export const useExperimentStore = create<ExperimentState>()(
  persist(
    (set, get) => ({
      experiments: [],
      counter: 0,
      record: (cfg, runs, label) => {
        const n = get().counter + 1
        const exp: Experiment = {
          id: `EXP-${String(n).padStart(3, '0')}`,
          createdAt: new Date().toISOString(),
          origin: runs.some((r) => r.source === 'backend') ? 'backend' : 'local',
          label,
          courses: cfg.courses.length,
          slots: cfg.timeSlots.length,
          searchSpace: searchSpaceSize(cfg),
          // Keep only the top measurements so the persisted history stays small.
          results: runs.map((r) => (isQuantum(r.result) ? { ...r.result, measurements: r.result.measurements.slice(0, 32) } : r.result)),
        }
        set({ experiments: [exp, ...get().experiments].slice(0, 200), counter: n })
        return exp
      },
      clear: () => set({ experiments: [] }),
    }),
    { name: 'quantum-scheduler-experiments' },
  ),
)
