import { CheckCircle2, MinusCircle, XCircle } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { checkConstraints } from '@/lib/scheduling'
import type { ProblemConfiguration, Timetable } from '@/types'

export default function ValidationPanel({ config, timetable }: { config: ProblemConfiguration; timetable: Timetable }) {
  const checks = checkConstraints(config, config.courses.map((c) => timetable.assignments.find((a) => a.courseId === c.id)?.slotId ?? ''))
  return (
    <Card>
      <CardHeader title="Constraint validation" action={<Badge tone={timetable.valid ? 'actual' : 'demo'}>{timetable.valid ? 'Valid schedule' : 'Invalid'}</Badge>} />
      <ul className="divide-y divide-line">
        {checks.map((c) => (
          <li key={c.id} className="flex gap-3 px-5 py-3 text-sm">
            {!c.enabled ? <MinusCircle className="mt-0.5 size-4 shrink-0 text-muted" /> : c.passed ? <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" /> : <XCircle className="mt-0.5 size-4 shrink-0 text-danger" />}
            <div>
              <p className="font-medium">{c.label} <span className="text-xs font-normal text-muted">{!c.enabled ? '· disabled' : c.passed ? '· satisfied' : '· violated'}</span></p>
              {c.enabled && c.details.map((d) => <p key={d} className="text-xs text-danger">{d}</p>)}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}
