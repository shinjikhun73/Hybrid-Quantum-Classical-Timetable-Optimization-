import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { ProblemConfiguration } from '@/types'

export type EntityKind = 'courses' | 'lecturers' | 'classrooms' | 'timeSlots' | 'studentGroups'

const sig = (c: ProblemConfiguration) => JSON.stringify(c)

/** Constraint definitions understood by the backend validator. Data itself comes from the API. */
const CONSTRAINTS: ProblemConfiguration['constraints'] = [
  { id: 'lecturer_conflict', label: 'Lecturer conflict', description: 'A lecturer cannot teach two courses in the same slot.', enabled: true },
  { id: 'classroom_conflict', label: 'Classroom conflict', description: 'A classroom cannot host two courses in the same slot.', enabled: true },
  { id: 'one_slot_per_course', label: 'Exactly one slot per course', description: 'Every course is assigned to exactly one time slot.', enabled: true },
  { id: 'lecturer_availability', label: 'Lecturer availability', description: 'Courses only run in slots their lecturer is available.', enabled: true },
  { id: 'student_conflict', label: 'Student conflict', description: 'Courses that share students cannot share a slot.', enabled: true },
]
const EMPTY: ProblemConfiguration = { courses: [], lecturers: [], classrooms: [], timeSlots: [], constraints: CONSTRAINTS, studentGroups: [] }

/** Returns a message when the record is still referenced and cannot be removed. */
export function usageBlocker(cfg: ProblemConfiguration, kind: EntityKind, id: string): string | null {
  if (kind === 'lecturers') {
    const used = cfg.courses.filter((c) => c.lecturerId === id).map((c) => c.id)
    if (used.length) return `Lecturer ${id} teaches ${used.join(', ')}. Reassign those courses first.`
  }
  if (kind === 'classrooms') {
    const used = cfg.courses.filter((c) => c.classroomId === id).map((c) => c.id)
    if (used.length) return `Room ${id} is the fixed room of ${used.join(', ')}. Change those courses first.`
  }
  return null
}

interface ConfigurationState {
  /** Working configuration shared by every page. */
  config: ProblemConfiguration
  /** Last saved snapshot (serialized) used for the unsaved-changes indicator. */
  savedSig: string
  dirty: boolean
  upsert: (kind: EntityKind, item: { id: string }, isEdit: boolean) => void
  remove: (kind: EntityKind, id: string) => string | null
  toggleConstraint: (id: string) => void
  hydrate: (config: ProblemConfiguration) => void
  markSaved: () => void
  reset: () => void
}

export const useConfigurationStore = create<ConfigurationState>()(
  persist(
    (set, get) => {
      const commit = (config: ProblemConfiguration) =>
        set((s) => ({ config, dirty: sig(config) !== s.savedSig }))
      return {
        config: EMPTY,
        savedSig: sig(EMPTY),
        dirty: false,
        upsert: (kind, item, isEdit) => {
          const cfg = get().config
          const list = (cfg[kind] ?? []) as { id: string }[]
          const nextList = isEdit ? list.map((x) => (x.id === item.id ? item : x)) : [...list, item]
          commit({ ...cfg, [kind]: nextList } as ProblemConfiguration)
        },
        remove: (kind, id) => {
          const cfg = get().config
          const blocker = usageBlocker(cfg, kind, id)
          if (blocker) return blocker
          let next: ProblemConfiguration = { ...cfg, [kind]: ((cfg[kind] ?? []) as { id: string }[]).filter((x) => x.id !== id) } as ProblemConfiguration
          if (kind === 'courses' && next.studentGroups) {
            next = { ...next, studentGroups: next.studentGroups.map((g) => ({ ...g, courseIds: g.courseIds.filter((c) => c !== id) })).filter((g) => g.courseIds.length > 1) }
          }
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
        hydrate: (config) => set({ config, savedSig: sig(config), dirty: false }),
        markSaved: () => set((s) => ({ savedSig: sig(s.config), dirty: false })),
        reset: () => commit({ ...get().config, courses: [], lecturers: [], classrooms: [], timeSlots: [], studentGroups: [] }),
      }
    },
    { name: 'quantum-scheduler-config-v2' },
  ),
)
