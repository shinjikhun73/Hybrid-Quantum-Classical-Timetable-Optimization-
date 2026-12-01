import type { Experiment, ProblemConfiguration, Timetable } from '@/types'

export function download(filename: string, content: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }))
  const a = document.createElement('a')
  a.href = url; a.download = filename; a.click()
  URL.revokeObjectURL(url)
}
const esc = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`

export function timetablesToCsv(cfg: ProblemConfiguration, timetables: Timetable[]) {
  const head = ['schedule_id', 'course_id', 'course_name', 'lecturer_id', 'classroom_id', 'slot', 'day', 'start', 'end', 'bitstring']
  const rows = timetables.flatMap((t) => t.assignments.map((a) => {
    const slot = cfg.timeSlots.find((s) => s.id === a.slotId)
    return [t.id, a.courseId, cfg.courses.find((c) => c.id === a.courseId)?.name, a.lecturerId, a.classroomId, slot?.label, slot?.day, slot?.start, slot?.end, t.bitstring]
  }))
  return [head, ...rows].map((r) => r.map(esc).join(',')).join('\n')
}

export function experimentRecords(exps: Experiment[]) {
  return exps.flatMap((e) => e.results.map((r) => ({
    experiment_id: e.id, created_at: e.createdAt, origin: e.origin, label: e.label, courses: e.courses, slots: e.slots, search_space: e.searchSpace,
    algorithm: r.algorithm, valid_schedules: r.validSchedules, execution_ms: Number(r.executionMs.toFixed(3)), effort: r.effort, effort_unit: r.effortUnit,
    success_probability: r.successProbability ?? '', iterations: r.iterations ?? '',
  })))
}
export function experimentsToCsv(exps: Experiment[]) {
  const rows = experimentRecords(exps)
  if (!rows.length) return ''
  const keys = Object.keys(rows[0])
  return [keys, ...rows.map((r) => keys.map((k) => (r as Record<string, unknown>)[k]))].map((r) => r.map(esc).join(',')).join('\n')
}
