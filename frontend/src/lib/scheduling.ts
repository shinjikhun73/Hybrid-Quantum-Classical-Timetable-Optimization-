import type { ProblemConfiguration, ScheduleAssignment } from '@/types'

/** Search space = (#slots)^(#courses); each course takes ceil(log2(slots)) qubits. */
export function searchSpaceSize(cfg: ProblemConfiguration) {
  return Math.pow(cfg.timeSlots.length, cfg.courses.length)
}
export const qubitsNeeded = (cfg: ProblemConfiguration) =>
  cfg.courses.length * Math.ceil(Math.log2(Math.max(2, cfg.timeSlots.length)))

export interface ConstraintCheck {
  id: string
  label: string
  enabled: boolean
  passed: boolean
  details: string[]
  courses: string[]
}

/** Evaluate every constraint for a course->slot assignment (index-aligned with cfg.courses). */
export function checkConstraints(cfg: ProblemConfiguration, slots: string[]): ConstraintCheck[] {
  const enabled = (id: string) => cfg.constraints.find((c) => c.id === id)?.enabled ?? false
  const mk = (id: string, label: string, details: string[], courses: string[]): ConstraintCheck => ({ id, label, enabled: enabled(id), passed: details.length === 0, details, courses })

  const lec: string[] = [], lecC = new Set<string>()
  for (let i = 0; i < cfg.courses.length; i++)
    for (let j = 0; j < i; j++)
      if (slots[i] === slots[j] && cfg.courses[i].lecturerId === cfg.courses[j].lecturerId) {
        lec.push(`Lecturer ${cfg.courses[i].lecturerId} teaches ${cfg.courses[j].id} and ${cfg.courses[i].id} in ${slots[i]}`)
        lecC.add(cfg.courses[i].id); lecC.add(cfg.courses[j].id)
      }

  // Mirrors the backend: a course with classroomId must get that room; the rest share the remaining free rooms.
  const room: string[] = [], roomC = new Set<string>()
  for (const slot of new Set(slots)) {
    const here = cfg.courses.filter((_, i) => slots[i] === slot)
    const open = cfg.classrooms.filter((r) => r.availableSlots.includes(slot))
    const fixed = new Map<string, string[]>()
    for (const c of here) if (c.classroomId) fixed.set(c.classroomId, [...(fixed.get(c.classroomId) ?? []), c.id])
    for (const [rid, ids] of fixed) {
      if (ids.length > 1) { room.push(`Room ${rid} hosts ${ids.join(' and ')} in ${slot}`); ids.forEach((id) => roomC.add(id)) }
      if (!open.some((r) => r.id === rid)) { room.push(`Room ${rid} is unavailable in ${slot}`); ids.forEach((id) => roomC.add(id)) }
    }
    const floating = here.filter((c) => !c.classroomId)
    const free = open.filter((r) => !fixed.has(r.id)).length
    if (floating.length > free) {
      room.push(`${slot}: ${floating.length} course${floating.length === 1 ? '' : 's'} without a fixed room but ${free} free classroom${free === 1 ? '' : 's'}`)
      floating.forEach((c) => roomC.add(c.id))
    }
  }

  const one: string[] = [], oneC: string[] = []
  cfg.courses.forEach((c, i) => {
    if (!cfg.timeSlots.some((t) => t.id === slots[i])) { one.push(`${c.id} has no valid time slot`); oneC.push(c.id) }
  })

  const av: string[] = [], avC: string[] = []
  cfg.courses.forEach((c, i) => {
    const l = cfg.lecturers.find((x) => x.id === c.lecturerId)
    if (!l?.availableSlots.includes(slots[i]) || !c.availableSlots.includes(slots[i])) { av.push(`${c.id} cannot run in ${slots[i]} (lecturer ${c.lecturerId} or course unavailable)`); avC.push(c.id) }
  })

  // Mirrors the backend: courses in one student group must all be in different slots.
  const stu: string[] = [], stuC = new Set<string>()
  for (const g of cfg.studentGroups ?? []) {
    const seen = new Map<string, string>()
    for (const id of g.courseIds) {
      const i = cfg.courses.findIndex((c) => c.id === id)
      if (i < 0) continue
      const other = seen.get(slots[i])
      if (other) { stu.push(`${other} and ${id} share students (${g.id}) but are both in ${slots[i]}`); stuC.add(other); stuC.add(id) }
      else seen.set(slots[i], id)
    }
  }

  return [
    mk('lecturer_conflict', 'Lecturer conflict', lec, [...lecC]),
    mk('classroom_conflict', 'Classroom conflict', room, [...roomC]),
    mk('one_slot_per_course', 'Exactly one slot per course', one, oneC),
    mk('lecturer_availability', 'Lecturer availability', av, avC),
    ...(cfg.constraints.some((c) => c.id === 'student_conflict') ? [mk('student_conflict', 'Student conflict', stu, [...stuC])] : []),
  ]
}

/** Validate an assignment against the enabled constraints and allocate classrooms greedily. */
export function validate(cfg: ProblemConfiguration, slots: string[]) {
  const checks = checkConstraints(cfg, slots).filter((c) => c.enabled)
  const conflicts = checks.flatMap((c) => c.details)
  const conflictCourses = [...new Set(checks.flatMap((c) => c.courses))]
  // Fixed rooms are reserved first so a floating course never takes a room another course is tied to.
  const used = new Map<string, Set<string>>()
  const taken = (slot: string) => { if (!used.has(slot)) used.set(slot, new Set()); return used.get(slot)! }
  cfg.courses.forEach((c, i) => { if (c.classroomId) taken(slots[i]).add(c.classroomId) })
  const assignments: ScheduleAssignment[] = cfg.courses.map((course, i) => {
    const slot = slots[i]
    if (course.classroomId) return { courseId: course.id, lecturerId: course.lecturerId, classroomId: course.classroomId, slotId: slot }
    const room = cfg.classrooms.find((r) => r.availableSlots.includes(slot) && !taken(slot).has(r.id))
    if (room) taken(slot).add(room.id)
    return { courseId: course.id, lecturerId: course.lecturerId, classroomId: room?.id ?? '—', slotId: slot }
  })
  return { valid: conflicts.length === 0, conflicts, conflictCourses, assignments }
}

/** Exhaustive enumeration of the configured search space (real computation, run locally). */
export function countValidSchedules(cfg: ProblemConfiguration) {
  const slots = cfg.timeSlots.map((s) => s.id)
  const n = cfg.courses.length
  if (!n || !slots.length) return 0
  let valid = 0
  const cur: string[] = new Array(n)
  const rec = (i: number) => {
    if (i === n) { if (validate(cfg, cur).valid) valid++; return }
    for (const s of slots) { cur[i] = s; rec(i + 1) }
  }
  rec(0)
  return valid
}
