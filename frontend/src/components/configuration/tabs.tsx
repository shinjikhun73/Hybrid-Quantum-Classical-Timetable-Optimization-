import { Badge } from '@/components/shared/Badge'
import { toast } from '@/stores/toastStore'
import { useConfigurationStore } from '@/stores/configurationStore'
import { validateClassroom, validateCourse, validateLecturer, validateStudentGroup, validateTimeSlot } from '@/lib/validation'
import type { Classroom, Course, Lecturer, StudentGroup, TimeSlot } from '@/types'
import EntityManager, { type FieldSpec } from './EntityManager'

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
const nextId = (prefix: string, ids: string[]) => {
  let n = ids.length + 1
  while (ids.includes(`${prefix}${String(n).padStart(2, '0')}`)) n++
  return `${prefix}${String(n).padStart(2, '0')}`
}
const num = (v: unknown) => String(v ?? '')
const s = (v: unknown) => String(v ?? '').trim()

function useShared() {
  const { config, upsert, remove } = useConfigurationStore()
  const slotOptions = config.timeSlots.map((t) => ({ value: t.id, label: t.label }))
  const slotLabel = (id: string) => config.timeSlots.find((t) => t.id === id)?.label ?? id
  const del = (kind: Parameters<typeof remove>[0], noun: string) => (item: { id: string }) => {
    const err = remove(kind, item.id)
    err ? toast.error(err) : toast.success(`${noun} ${item.id} deleted`)
  }
  const save = (kind: Parameters<typeof upsert>[0], noun: string) => (item: { id: string }, isEdit: boolean) => {
    upsert(kind, item, isEdit)
    toast.success(`${noun} ${item.id} ${isEdit ? 'updated' : 'added'}`)
  }
  return { config, slotOptions, slotLabel, del, save }
}

const SlotChips = ({ ids, label, total }: { ids: string[]; label: (id: string) => string; total: number }) =>
  ids.length === 0 ? <span className="text-xs text-danger">None</span> : ids.length === total && total > 1 ? <Badge tone="neutral">All slots</Badge> : (
    <div className="flex flex-wrap gap-1">{ids.map((i) => <Badge key={i} tone="primary">{label(i)}</Badge>)}</div>
  )

export function CoursesTab() {
  const { config, slotOptions, slotLabel, del, save } = useShared()
  const fields: FieldSpec[] = [
    { key: 'id', label: 'Course ID', type: 'text', lockOnEdit: true, placeholder: 'C05' },
    { key: 'name', label: 'Course name', type: 'text', placeholder: 'e.g. Algorithms' },
    { key: 'lecturerId', label: 'Assigned lecturer', type: 'select', options: config.lecturers.map((l) => ({ value: l.id, label: `${l.id} — ${l.name}` })) },
    { key: 'classroomId', label: 'Fixed room', type: 'select', options: [{ value: '', label: 'Any free room' }, ...config.classrooms.map((r) => ({ value: r.id, label: `${r.id} — ${r.name}` }))], hint: 'A fixed room makes courses that share it unable to share a slot.' },
    { key: 'duration', label: 'Duration (hours)', type: 'number' },
    { key: 'availableSlots', label: 'Available time slots', type: 'slots' },
  ]
  return (
    <EntityManager<Course>
      noun="Course" items={config.courses} fields={fields} slotOptions={slotOptions}
      columns={[
        { header: 'ID', render: (c) => <span className="font-mono text-xs">{c.id}</span> },
        { header: 'Name', render: (c) => <span className="font-medium">{c.name}</span> },
        { header: 'Lecturer', render: (c) => c.lecturerId },
        { header: 'Room', render: (c) => c.classroomId ?? <span className="text-muted">Any</span> },
        { header: 'Duration', render: (c) => `${c.duration} h` },
        { header: 'Available slots', render: (c) => <SlotChips ids={c.availableSlots} label={slotLabel} total={slotOptions.length} /> },
      ]}
      newValues={() => ({ id: nextId('C', config.courses.map((c) => c.id)), name: '', lecturerId: '', classroomId: '', duration: '2', availableSlots: slotOptions.map((o) => o.value) })}
      toValues={(c) => ({ id: c.id, name: c.name, lecturerId: c.lecturerId, classroomId: c.classroomId ?? '', duration: num(c.duration), availableSlots: c.availableSlots })}
      build={(v) => {
        const existing = config.courses.find((c) => c.id === s(v.id))
        return {
          id: s(v.id),
          name: s(v.name),
          lecturerId: s(v.lecturerId),
          classroomId: s(v.classroomId) || null,
          duration: Number(v.duration),
          availableSlots: v.availableSlots as string[],
          timePrefs: existing?.timePrefs ?? {},
          roomPref: existing?.roomPref ?? 0,
        }
      }}
      validate={(v, e) => validateCourse(config, v, e)}
      onSave={save('courses', 'Course')} onDelete={del('courses', 'Course')}
      searchText={(c) => `${c.id} ${c.name} ${c.lecturerId}`}
      filter={{ label: 'Lecturer', options: config.lecturers.map((l) => ({ value: l.id, label: l.id })), match: (c, v) => c.lecturerId === v }}
    />
  )
}

export function LecturersTab() {
  const { config, slotOptions, slotLabel, del, save } = useShared()
  const fields: FieldSpec[] = [
    { key: 'id', label: 'Lecturer ID', type: 'text', lockOnEdit: true, placeholder: 'L04' },
    { key: 'name', label: 'Lecturer name', type: 'text' },
    { key: 'availableSlots', label: 'Available time slots', type: 'slots', hint: 'Used by the lecturer-availability constraint.' },
  ]
  return (
    <EntityManager<Lecturer>
      noun="Lecturer" items={config.lecturers} fields={fields} slotOptions={slotOptions}
      columns={[
        { header: 'ID', render: (c) => <span className="font-mono text-xs">{c.id}</span> },
        { header: 'Name', render: (c) => <span className="font-medium">{c.name}</span> },
        { header: 'Courses', render: (c) => config.courses.filter((x) => x.lecturerId === c.id).map((x) => x.id).join(', ') || <span className="text-muted">—</span> },
        { header: 'Available slots', render: (c) => <SlotChips ids={c.availableSlots} label={slotLabel} total={slotOptions.length} /> },
      ]}
      newValues={() => ({ id: nextId('L', config.lecturers.map((c) => c.id)), name: '', availableSlots: slotOptions.map((o) => o.value) })}
      toValues={(c) => ({ id: c.id, name: c.name, availableSlots: c.availableSlots })}
      build={(v) => ({ id: s(v.id), name: s(v.name), availableSlots: v.availableSlots as string[] })}
      validate={(v, e) => validateLecturer(config, v, e)}
      onSave={save('lecturers', 'Lecturer')} onDelete={del('lecturers', 'Lecturer')}
      searchText={(c) => `${c.id} ${c.name}`}
      filter={{ label: 'Available in', options: slotOptions, match: (c, v) => c.availableSlots.includes(v) }}
    />
  )
}

export function ClassroomsTab() {
  const { config, slotOptions, slotLabel, del, save } = useShared()
  const fields: FieldSpec[] = [
    { key: 'id', label: 'Classroom ID', type: 'text', lockOnEdit: true, placeholder: 'R03' },
    { key: 'name', label: 'Classroom name', type: 'text' },
    { key: 'capacity', label: 'Capacity (optional)', type: 'number' },
    { key: 'availableSlots', label: 'Availability', type: 'slots' },
  ]
  return (
    <EntityManager<Classroom>
      noun="Classroom" items={config.classrooms} fields={fields} slotOptions={slotOptions}
      columns={[
        { header: 'ID', render: (c) => <span className="font-mono text-xs">{c.id}</span> },
        { header: 'Name', render: (c) => <span className="font-medium">{c.name}</span> },
        { header: 'Capacity', render: (c) => c.capacity ?? <span className="text-muted">—</span> },
        { header: 'Availability', render: (c) => <SlotChips ids={c.availableSlots} label={slotLabel} total={slotOptions.length} /> },
      ]}
      newValues={() => ({ id: nextId('R', config.classrooms.map((c) => c.id)), name: '', capacity: '', availableSlots: slotOptions.map((o) => o.value) })}
      toValues={(c) => ({ id: c.id, name: c.name, capacity: num(c.capacity), availableSlots: c.availableSlots })}
      build={(v) => ({ id: s(v.id), name: s(v.name), capacity: s(v.capacity) ? Number(v.capacity) : undefined, availableSlots: v.availableSlots as string[] })}
      validate={(v, e) => validateClassroom(config, v, e)}
      onSave={save('classrooms', 'Classroom')} onDelete={del('classrooms', 'Classroom')}
      searchText={(c) => `${c.id} ${c.name}`}
      filter={{ label: 'Available in', options: slotOptions, match: (c, v) => c.availableSlots.includes(v) }}
    />
  )
}

export function TimeSlotsTab() {
  const { config, slotOptions, del, save } = useShared()
  const fields: FieldSpec[] = [
    { key: 'id', label: 'Slot ID', type: 'text', lockOnEdit: true, placeholder: 'S5' },
    { key: 'label', label: 'Slot name', type: 'text', placeholder: 'Slot 5' },
    { key: 'day', label: 'Day', type: 'select', options: DAYS.map((d) => ({ value: d, label: d })) },
    { key: 'start', label: 'Start time', type: 'time' },
    { key: 'end', label: 'End time', type: 'time' },
  ]
  return (
    <EntityManager<TimeSlot>
      noun="Time slot" items={config.timeSlots} fields={fields} slotOptions={slotOptions}
      columns={[
        { header: 'ID', render: (c) => <span className="font-mono text-xs">{c.id}</span> },
        { header: 'Name', render: (c) => <span className="font-medium">{c.label}</span> },
        { header: 'Day', render: (c) => c.day },
        { header: 'Start', render: (c) => c.start },
        { header: 'End', render: (c) => c.end },
      ]}
      newValues={() => ({ id: `S${config.timeSlots.length + 1}`, label: `Slot ${config.timeSlots.length + 1}`, day: 'Monday', start: '', end: '' })}
      toValues={(c) => ({ ...c })}
      build={(v) => ({ id: s(v.id), label: s(v.label), day: s(v.day), start: s(v.start), end: s(v.end) })}
      validate={(v, e) => validateTimeSlot(config, v, e)}
      onSave={save('timeSlots', 'Time slot')} onDelete={del('timeSlots', 'Time slot')}
      searchText={(c) => `${c.id} ${c.label} ${c.day}`}
      filter={{ label: 'Day', options: DAYS.map((d) => ({ value: d, label: d })), match: (c, v) => c.day === v }}
    />
  )
}

export function StudentGroupsTab() {
  const { config, upsert, remove } = useConfigurationStore()
  const groups = config.studentGroups ?? []
  const courseOptions = config.courses.map((c) => ({ value: c.id, label: `${c.id} — ${c.name}` }))
  const save = (group: StudentGroup, isEdit: boolean) => {
    upsert('studentGroups', group, isEdit)
    toast.success(`Student group ${group.id} ${isEdit ? 'updated' : 'added'}`)
  }
  const del = (group: StudentGroup) => {
    const error = remove('studentGroups', group.id)
    error ? toast.error(error) : toast.success(`Student group ${group.id} deleted`)
  }
  return (
    <EntityManager<StudentGroup>
      noun="Student group" items={groups}
      fields={[
        { key: 'id', label: 'Group ID', type: 'text', lockOnEdit: true, placeholder: 'G05' },
        { key: 'label', label: 'Group name or source', type: 'text', placeholder: 'e.g. Shared students' },
        { key: 'courseIds', label: 'Courses attended by this group', type: 'multi-select', options: courseOptions, hint: 'Select at least two courses. They cannot share a time slot while Student conflict is enabled.' },
      ]}
      slotOptions={[]}
      columns={[
        { header: 'ID', render: (g) => <span className="font-mono text-xs">{g.id}</span> },
        { header: 'Group', render: (g) => g.label || <span className="text-muted">—</span> },
        { header: 'Courses', render: (g) => (
          <div className="flex flex-wrap gap-1">
            {g.courseIds.map((id) => {
              const course = config.courses.find((c) => c.id === id)
              return <Badge key={id} tone="primary">{id}{course ? ` · ${course.name}` : ''}</Badge>
            })}
          </div>
        ) },
      ]}
      newValues={() => ({ id: nextId('G', groups.map((g) => g.id)), label: '', courseIds: [] })}
      toValues={(g) => ({ id: g.id, label: g.label, courseIds: g.courseIds })}
      build={(v) => ({ id: s(v.id), label: s(v.label), courseIds: Array.isArray(v.courseIds) ? v.courseIds : [] })}
      validate={(v, e) => validateStudentGroup(config, v, e)}
      onSave={save} onDelete={del}
      searchText={(g) => `${g.id} ${g.label} ${g.courseIds.join(' ')}`}
    />
  )
}
