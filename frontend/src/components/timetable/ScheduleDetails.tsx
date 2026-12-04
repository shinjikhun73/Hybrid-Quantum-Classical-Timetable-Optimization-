import { Download } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import { bitsPerCourse } from '@/lib/problemSize'
import { download, timetablesToCsv } from '@/lib/export'
import { toast } from '@/stores/toastStore'
import type { ProblemConfiguration, Timetable } from '@/types'

export default function ScheduleDetails({ config, timetable, all }: { config: ProblemConfiguration; timetable: Timetable; all: Timetable[] }) {
  const b = bitsPerCourse(config)
  const exp = (list: Timetable[], name: string) => { download(name, timetablesToCsv(config, list), 'text/csv'); toast.success(`Exported ${list.length} schedule${list.length === 1 ? '' : 's'} to ${name}`) }
  return (
    <Card>
      <CardHeader title={`Schedule details · ${timetable.id}`} subtitle={timetable.bitstring ? `Encoding ${timetable.bitstring}` : undefined} />
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-surface text-xs text-muted"><tr>{['Course', 'Lecturer', 'Classroom', 'Time slot', 'Bits'].map((h) => <th key={h} className="px-4 py-2 font-medium">{h}</th>)}</tr></thead>
          <tbody>
            {timetable.assignments.map((a, i) => {
              const slot = config.timeSlots.find((s) => s.id === a.slotId)
              return (
                <tr key={a.courseId} className="border-t border-line">
                  <td className="px-4 py-2.5"><span className="font-mono text-xs">{a.courseId}</span> {config.courses.find((c) => c.id === a.courseId)?.name}</td>
                  <td className="px-4 py-2.5">{a.lecturerId ?? '—'}</td>
                  <td className="px-4 py-2.5">{a.classroomId ?? '—'}</td>
                  <td className="px-4 py-2.5">{slot?.label} <span className="text-xs text-muted">{slot?.start}–{slot?.end}</span></td>
                  <td className="px-4 py-2.5 font-mono text-xs text-quantum">{timetable.bitstring?.slice(i * b, (i + 1) * b)}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap gap-2 border-t border-line p-4">
        <Button onClick={() => exp([timetable], `${timetable.id}.csv`)}><Download className="size-4" />Export this schedule (CSV)</Button>
        {all.length > 1 && <Button onClick={() => exp(all, 'valid-schedules.csv')}><Download className="size-4" />Export all {all.length} (CSV)</Button>}
      </div>
    </Card>
  )
}
