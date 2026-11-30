import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { sampleConfiguration } from '@/data/mockData'
import type { ProblemConfiguration } from '@/types'

export type EntityKind = 'courses' | 'lecturers' | 'classrooms' | 'timeSlots'

const sig = (c: ProblemConfiguration) => JSON.stringify(c)
const sampleSig = sig(sampleConfiguration)

/** Returns a message when the record is still referenced and cannot be removed. */
export function usageBlocker(cfg: ProblemConfiguration, kind: EntityKind, id: string): string | null {
  if (kind === 'lecturers') {
    const used = cfg.courses.filter((c) => c.lecturerId === id).map((c) => c.id)
    if (used.length) return `Lecturer ${id} teaches ${used.join(', ')}. Reassign those courses first.`
  }
  return null
}

interface ConfigurationState {
  /** Working configuration shared by every page. */
  config: ProblemConfiguration
  /** Last saved snapshot (serialized) used for the unsaved-changes indicator. */
  savedSig: string
  isSample: boolean
  dirty: boolean
  upsert: (kind: EntityKind, item: { id: string }, isEdit: boolean) => void
  remove: (kind: EntityKind, id: string) => string | null
  toggleConstraint: (id: string) => void
  hydrate: (config: ProblemConfiguration) => void
  markSaved: () => void
  loadSample: () => void
  reset: () => void
}

export const useConfigurationStore = create<ConfigurationState>()(
  persist(
    (set, get) => {
      const commit = (config: ProblemConfiguration) =>
        set((s) => ({ config, isSample: sig(config) === sampleSig, dirty: sig(config) !== s.savedSig }))
      return {
        config: sampleConfiguration,
        savedSig: sampleSig,
        isSample: true,
        dirty: false,
        upsert: (kind, item, isEdit) => {
          const cfg = get().config
          const list = cfg[kind] as { id: string }[]
          const nextList = isEdit ? list.map((x) => (x.id === item.id ? item : x)) : [...list, item]
          commit({ ...cfg, [kind]: nextList } as ProblemConfiguration)
        },
        remove: (kind, id) => {
          const cfg = get().config
          const blocker = usageBlocker(cfg, kind, id)
          if (blocker) return blocker
          let next: ProblemConfiguration = { ...cfg, [kind]: (cfg[kind] as { id: string }[]).filter((x) => x.id !== id) } as ProblemConfiguration
          if (kind === 'timeSlots') {
            const strip = <T extends { availableSlots: string[] }>(xs: T[]) => xs.map((x) => ({ ...x, availableSlots: x.availableSlots.filter((s) => s !== id) }))
            next = { ...next, courses: strip(next.courses), lecturers: strip(next.lecturers), classrooms: strip(next.classrooms) }
          }
          commit(next)
          return null
        },
        toggleConstraint: (id) => {
          const cfg = get().config
          commit({ ...cfg, constraints: cfg.constraints.map((c) => (c.id === id ? { ...c, enabled: !c.enabled } : c)) })
        },
        hydrate: (config) => set({ config, savedSig: sig(config), isSample: sig(config) === sampleSig, dirty: false }),
        markSaved: () => set((s) => ({ savedSig: sig(s.config), dirty: false })),
        loadSample: () => commit(sampleConfiguration),
        reset: () => commit({ ...sampleConfiguration, courses: [], lecturers: [], classrooms: [], timeSlots: [] }),
      }
    },
    { name: 'quantum-scheduler-config' },
  ),
)
