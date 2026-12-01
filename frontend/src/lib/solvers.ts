import type { AlgorithmResult, ProblemConfiguration, Timetable } from '@/types'
import { decodeBitstring, encodeSlots } from './encoding'
import { searchSpaceSize, validate } from './scheduling'

export const STORE_CAP = 1000
export const BRUTE_FORCE_LIMIT = 100_000
export interface SolveOutput { result: AlgorithmResult; timetables: Timetable[]; totalValid: number }

export function makeTimetable(cfg: ProblemConfiguration, slots: string[], id: string, extra?: Partial<Timetable>): Timetable {
  const v = validate(cfg, slots)
  return { id, assignments: v.assignments, valid: v.valid, conflicts: v.conflicts, conflictCourses: v.conflictCourses, bitstring: encodeSlots(cfg, slots), ...extra }
}

/** Evaluate every candidate in the search space. */
export function bruteForce(cfg: ProblemConfiguration): SolveOutput {
  const t0 = performance.now()
  const slots = cfg.timeSlots.map((s) => s.id)
  const n = cfg.courses.length
  const idx = new Array(n).fill(0)
  const timetables: Timetable[] = []
  let evaluated = 0, totalValid = 0
  for (;;) {
    const pick = idx.map((i: number) => slots[i])
    evaluated++
    if (validate(cfg, pick).valid) {
      totalValid++
      if (timetables.length < STORE_CAP) timetables.push(makeTimetable(cfg, pick, `BF-${totalValid}`))
    }
    let k = n - 1
    while (k >= 0 && ++idx[k] === slots.length) idx[k--] = 0
    if (k < 0) break
  }
  return { result: { algorithm: 'brute-force', validSchedules: totalValid, executionMs: performance.now() - t0, effort: evaluated, effortUnit: 'candidate evaluations' }, timetables, totalValid }
}

/** Depth-first assignment with pruning of partial schedules that already violate a constraint. */
export function backtracking(cfg: ProblemConfiguration): SolveOutput {
  const t0 = performance.now()
  const slots = cfg.timeSlots.map((s) => s.id)
  const n = cfg.courses.length
  const timetables: Timetable[] = []
  let nodes = 0, totalValid = 0
  const cur: string[] = []
  const rec = (i: number) => {
    if (i === n) {
      totalValid++
      if (timetables.length < STORE_CAP) timetables.push(makeTimetable(cfg, [...cur], `BT-${totalValid}`))
      return
    }
    for (const s of slots) {
      nodes++
      cur[i] = s
      // Partial check: only the first i+1 courses are assigned.
      if (validate({ ...cfg, courses: cfg.courses.slice(0, i + 1) }, cur.slice(0, i + 1)).valid) rec(i + 1)
    }
    cur.length = i
  }
  if (n > 0 && slots.length > 0) rec(0)
  return { result: { algorithm: 'backtracking', validSchedules: totalValid, executionMs: performance.now() - t0, effort: nodes, effortUnit: 'search nodes' }, timetables, totalValid }
}

export const bruteForceBlocker = (cfg: ProblemConfiguration) =>
  searchSpaceSize(cfg) > BRUTE_FORCE_LIMIT ? `Search space of ${searchSpaceSize(cfg).toLocaleString()} exceeds the in-browser limit of ${BRUTE_FORCE_LIMIT.toLocaleString()}.` : null

/** Decode a measured bitstring into a validated timetable; null when it maps to a non-existent slot. */
export function decodeToTimetable(cfg: ProblemConfiguration, bits: string): Timetable | null {
  const slots = decodeBitstring(cfg, bits)
  return slots ? makeTimetable(cfg, slots, bits) : null
}
