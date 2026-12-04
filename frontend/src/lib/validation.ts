import type { ProblemConfiguration } from '@/types'

export type FormValues = Record<string, string | string[]>
export type FormErrors = Record<string, string>

const ID_RE = /^[A-Za-z][A-Za-z0-9_-]*$/
/** Time slots may also be plain numbers, as in the seed and UniTime data (0, 1, 2, 3). */
const SLOT_ID_RE = /^(?:[A-Za-z][A-Za-z0-9_-]*|\d+)$/
const str = (v: string | string[] | undefined) => (Array.isArray(v) ? '' : (v ?? '')).trim()

function checkId(v: FormValues, existing: string[], editing: boolean, e: FormErrors, re = ID_RE) {
  const id = str(v.id)
  if (!id) e.id = 'ID is required'
  else if (!re.test(id)) e.id = re === SLOT_ID_RE ? 'A number, or start with a letter; letters, digits, - and _ only' : 'Start with a letter; letters, digits, - and _ only'
  else if (id.length > 12) e.id = 'Maximum 12 characters'
  else if (!editing && existing.some((x) => x.toLowerCase() === id.toLowerCase())) e.id = `ID "${id}" already exists`
}
function checkName(v: FormValues, e: FormErrors, key = 'name') {
  const n = str(v[key])
  if (!n) e[key] = 'Required'
  else if (n.length > 60) e[key] = 'Maximum 60 characters'
}

export const validateCourse = (cfg: ProblemConfiguration, v: FormValues, editing: boolean): FormErrors => {
  const e: FormErrors = {}
  checkId(v, cfg.courses.map((c) => c.id), editing, e)
  checkName(v, e)
  if (!str(v.lecturerId)) e.lecturerId = 'Select a lecturer'
  const d = Number(str(v.duration))
  if (!Number.isInteger(d) || d < 1 || d > 4) e.duration = 'Whole hours between 1 and 4'
  if ((v.availableSlots as string[]).length === 0) e.availableSlots = 'Select at least one slot'
  return e
}
export const validateLecturer = (cfg: ProblemConfiguration, v: FormValues, editing: boolean): FormErrors => {
  const e: FormErrors = {}
  checkId(v, cfg.lecturers.map((c) => c.id), editing, e)
  checkName(v, e)
  if ((v.availableSlots as string[]).length === 0) e.availableSlots = 'Select at least one slot'
  return e
}
export const validateClassroom = (cfg: ProblemConfiguration, v: FormValues, editing: boolean): FormErrors => {
  const e: FormErrors = {}
  checkId(v, cfg.classrooms.map((c) => c.id), editing, e)
  checkName(v, e)
  const cap = str(v.capacity)
  if (cap && (!/^\d+$/.test(cap) || Number(cap) < 1 || Number(cap) > 1000)) e.capacity = 'Whole number between 1 and 1000'
  if ((v.availableSlots as string[]).length === 0) e.availableSlots = 'Select at least one slot'
  return e
}
export const validateTimeSlot = (cfg: ProblemConfiguration, v: FormValues, editing: boolean): FormErrors => {
  const e: FormErrors = {}
  checkId(v, cfg.timeSlots.map((c) => c.id), editing, e, SLOT_ID_RE)
  checkName(v, e, 'label')
  const s = str(v.start), en = str(v.end)
  if (!s) e.start = 'Required'
  if (!en) e.end = 'Required'
  if (s && en && s >= en) e.end = 'End must be after start'
  if (s && en && s < en) {
    const clash = cfg.timeSlots.find((t) => t.id !== str(v.id) && t.day === v.day && s < t.end && en > t.start)
    if (clash) e.start = `Overlaps ${clash.label} (${clash.start}–${clash.end}) on ${clash.day}`
  }
  return e
}
export const validateStudentGroup = (cfg: ProblemConfiguration, v: FormValues, editing: boolean): FormErrors => {
  const e: FormErrors = {}
  checkId(v, (cfg.studentGroups ?? []).map((g) => g.id), editing, e)
  checkName(v, e, 'label')
  const courseIds = Array.isArray(v.courseIds) ? v.courseIds : []
  if (courseIds.length < 2) e.courseIds = 'Select at least two courses'
  else if (courseIds.some((id) => !cfg.courses.some((c) => c.id === id))) e.courseIds = 'Remove courses that no longer exist'
  return e
}

export interface Issue { level: 'error' | 'warning'; text: string }
/** Whole-configuration consistency checks used by the summary panel. */
export function configurationIssues(cfg: ProblemConfiguration): Issue[] {
  const out: Issue[] = []
  if (!cfg.courses.length) out.push({ level: 'error', text: 'No courses defined' })
  if (!cfg.timeSlots.length) out.push({ level: 'error', text: 'No time slots defined' })
  if (!cfg.classrooms.length) out.push({ level: 'error', text: 'No classrooms defined' })
  const lect = cfg.constraints.find((c) => c.id === 'lecturer_availability')?.enabled
  for (const c of cfg.courses) {
    const l = cfg.lecturers.find((x) => x.id === c.lecturerId)
    if (!l) { out.push({ level: 'error', text: `${c.id}: lecturer ${c.lecturerId} does not exist` }); continue }
    const usable = c.availableSlots.filter((s) => !lect || l.availableSlots.includes(s))
    if (!usable.length) out.push({ level: 'error', text: `${c.id} ${c.name} has no slot where its lecturer is available` })
  }
  for (const l of cfg.lecturers) {
    const n = cfg.courses.filter((c) => c.lecturerId === l.id).length
    if (n > l.availableSlots.length) out.push({ level: 'error', text: `${l.id} teaches ${n} courses but has only ${l.availableSlots.length} available slots` })
    if (n === 0) out.push({ level: 'warning', text: `${l.id} has no assigned courses` })
  }
  if (!cfg.constraints.some((c) => c.enabled)) out.push({ level: 'warning', text: 'All constraints are disabled; every schedule would be valid' })
  if (cfg.constraints.find((c) => c.id === 'student_conflict')?.enabled && !(cfg.studentGroups?.length)) {
    out.push({ level: 'warning', text: 'Student conflict is enabled but no student groups are defined; this constraint has no effect' })
  }
  return out
}
