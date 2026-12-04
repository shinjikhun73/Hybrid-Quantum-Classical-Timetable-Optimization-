import { cn } from '@/lib/utils'
import type { ProblemConfiguration, Timetable } from '@/types'

const TINTS = ['#EEF2FF', '#F1EEFD', '#E7F7F0', '#FFF6E5', '#E8F4FB', '#FBEAF1']
const EDGES = ['#315FE8', '#8065E8', '#16A36A', '#E6A23C', '#2F9BCF', '#D4568C']
/** Column id for courses the validator left without a classroom. */
const NO_ROOM = '—'

export default function TimetableGrid({ config, timetable }: { config: ProblemConfiguration; timetable: Timetable }) {
  // A course with no fixed room gets no room from the validator either, so it needs its own column.
  const hasUnassigned = timetable.assignments.some((a) => !a.classroomId)
  const cols = [...config.classrooms.map((r) => ({ id: r.id, label: r.name })), ...(hasUnassigned ? [{ id: NO_ROOM, label: 'No classroom' }] : [])]
  const bad = new Set(timetable.conflictCourses ?? [])
  return (
    <div className="overflow-x-auto">
      <div className="grid min-w-[520px] gap-px rounded-lg border border-line bg-line text-sm" style={{ gridTemplateColumns: `140px repeat(${cols.length}, minmax(150px, 1fr))` }}>
        <div className="bg-surface p-3 text-xs font-medium text-muted">Time slot</div>
        {cols.map((c) => <div key={c.id} className="bg-surface p-3 text-xs font-medium text-muted">{c.label}</div>)}
        {config.timeSlots.map((slot) => (
          <div key={slot.id} className="contents">
            <div className="bg-white p-3">
              <p className="font-medium">{slot.label}</p>
              <p className="text-xs text-muted">{slot.day} · {slot.start}–{slot.end}</p>
            </div>
            {cols.map((col) => {
              const here = timetable.assignments.filter((a) => a.slotId === slot.id && (a.classroomId ?? NO_ROOM) === col.id)
              return (
                <div key={col.id} className="min-h-[64px] space-y-1.5 bg-white p-2">
                  {here.map((a) => {
                    const ci = config.courses.findIndex((c) => c.id === a.courseId)
                    const course = config.courses[ci]
                    const conflict = bad.has(a.courseId)
                    return (
                      <div key={a.courseId} className={cn('rounded-md border-l-[3px] px-2.5 py-1.5', conflict && 'ring-1 ring-danger')}
                        style={{ background: conflict ? '#FDECEC' : TINTS[ci % TINTS.length], borderLeftColor: conflict ? '#DC5555' : EDGES[ci % EDGES.length] }}>
                        <p className="text-xs font-semibold">{a.courseId} · {course?.name}</p>
                        <p className="text-[11px] text-muted">{a.lecturerId ?? course?.lecturerId} · {col.id === NO_ROOM ? 'no room' : col.id}</p>
                      </div>
                    )
                  })}
                </div>
              )
            })}
          </div>
        ))}
      </div>
    </div>
  )
}
