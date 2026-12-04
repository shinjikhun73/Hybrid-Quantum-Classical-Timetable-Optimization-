import { useMemo } from 'react'
import { CheckCircle2, CircleAlert, TriangleAlert } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { configurationIssues } from '@/lib/validation'
import { countValidSchedules, qubitsNeeded, searchSpaceSize } from '@/lib/scheduling'
import { fmt } from '@/lib/utils'
import { useConfigurationStore } from '@/stores/configurationStore'

export default function ConfigSummary() {
  const config = useConfigurationStore((s) => s.config)
  const issues = useMemo(() => configurationIssues(config), [config])
  const space = searchSpaceSize(config)
  const valid = useMemo(() => (space > 0 && space <= 100_000 && !issues.some((i) => i.level === 'error' && /No /.test(i.text)) ? countValidSchedules(config) : null), [config, space, issues])
  const rows: [string, string][] = [
    ['Courses', String(config.courses.length)],
    ['Student groups', String(config.studentGroups?.length ?? 0)],
    ['Lecturers', String(config.lecturers.length)],
    ['Classrooms', String(config.classrooms.length)],
    ['Time slots', String(config.timeSlots.length)],
    ['Binary variables (qubits)', String(qubitsNeeded(config))],
    ['Search space', fmt(space)],
    ['Valid schedules', valid === null ? 'n/a' : fmt(valid)],
  ]
  const errors = issues.filter((i) => i.level === 'error').length
  return (
    <Card>
      <CardHeader title="Configuration summary" subtitle="Shared with all pages" />
      <dl className="space-y-2 p-5 text-sm">
        {rows.map(([k, v]) => <div key={k} className="flex justify-between"><dt className="text-muted">{k}</dt><dd className="font-semibold">{v}</dd></div>)}
      </dl>
      <div className="border-t border-line p-5">
        <p className="mb-2 flex items-center gap-2 text-sm font-semibold">
          {errors === 0 ? <><CheckCircle2 className="size-4 text-success" />Configuration is consistent</> : <><CircleAlert className="size-4 text-danger" />{errors} issue{errors > 1 ? 's' : ''} to fix</>}
        </p>
        <ul className="space-y-1.5 text-xs">
          {issues.map((i) => (
            <li key={i.text} className="flex gap-2">
              {i.level === 'error' ? <CircleAlert className="mt-0.5 size-3.5 shrink-0 text-danger" /> : <TriangleAlert className="mt-0.5 size-3.5 shrink-0 text-warning" />}
              <span>{i.text}</span>
            </li>
          ))}
        </ul>
        {valid === 0 && <p className="mt-3 text-xs text-danger">No valid schedule exists for this configuration.</p>}
      </div>
    </Card>
  )
}
