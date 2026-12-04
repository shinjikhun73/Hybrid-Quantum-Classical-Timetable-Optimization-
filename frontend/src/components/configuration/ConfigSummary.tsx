import { useMemo } from 'react'
import { CheckCircle2, CircleAlert, TriangleAlert } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { configurationIssues } from '@/lib/validation'
import { qubitsNeeded, searchSpaceSize } from '@/lib/problemSize'
import { fmt } from '@/lib/utils'
import { useValidScheduleCount } from '@/hooks/useValidScheduleCount'
import { useConfigurationStore } from '@/stores/configurationStore'

export default function ConfigSummary() {
  const config = useConfigurationStore((s) => s.config)
  const issues = useMemo(() => configurationIssues(config), [config])
  const space = searchSpaceSize(config)
  const validCount = useValidScheduleCount(config)
  const rows: [string, string][] = [
    ['Courses', String(config.courses.length)],
    ['Student groups', String(config.studentGroups?.length ?? 0)],
    ['Lecturers', String(config.lecturers.length)],
    ['Classrooms', String(config.classrooms.length)],
    ['Time slots', String(config.timeSlots.length)],
    ['Binary variables (qubits)', String(qubitsNeeded(config))],
    ['Search space', fmt(space)],
  ]
  const errors = issues.filter((i) => i.level === 'error').length
  return (
    <Card>
      <CardHeader title="Configuration summary" subtitle="Shared with all pages" />
      <dl className="space-y-2 p-5 text-sm">
        {rows.map(([k, v]) => <div key={k} className="flex justify-between"><dt className="text-muted">{k}</dt><dd className="font-semibold">{v}</dd></div>)}
        <div className="flex justify-between">
          <dt className="text-muted">Valid schedules</dt>
          <dd className="font-semibold">{validCount.value === null ? '—' : fmt(validCount.value)}</dd>
        </div>
      </dl>
      <div className="px-5 pb-4">
        <button type="button" disabled={validCount.running} onClick={validCount.count} className="text-xs font-medium text-primary hover:underline disabled:text-muted">
          {validCount.running ? 'Counting…' : validCount.value === null ? 'Count with backend (brute force)' : 'Recount with backend'}
        </button>
        {validCount.error && <p className="mt-1 text-xs text-danger">{validCount.error}</p>}
      </div>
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
        {validCount.value === 0 && <p className="mt-3 text-xs text-danger">The backend found no valid schedule for this configuration.</p>}
      </div>
    </Card>
  )
}
