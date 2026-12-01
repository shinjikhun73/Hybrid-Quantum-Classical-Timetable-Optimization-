import type { ProblemConfiguration, Timetable } from '@/types'
import { decodeBitstring, encodeSlots } from './encoding'
import { validate } from './scheduling'

/** Build a validated timetable for a course->slot pick (used by the manual checker and bitstring decoder). */
export function makeTimetable(cfg: ProblemConfiguration, slots: string[], id: string, extra?: Partial<Timetable>): Timetable {
  const v = validate(cfg, slots)
  return { id, assignments: v.assignments, valid: v.valid, conflicts: v.conflicts, conflictCourses: v.conflictCourses, bitstring: encodeSlots(cfg, slots), ...extra }
}

/** Decode a measured bitstring into a validated timetable; null when it maps to a non-existent slot. */
export function decodeToTimetable(cfg: ProblemConfiguration, bits: string): Timetable | null {
  const slots = decodeBitstring(cfg, bits)
  return slots ? makeTimetable(cfg, slots, bits) : null
}
