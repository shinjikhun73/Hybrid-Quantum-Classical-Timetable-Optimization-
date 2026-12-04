import { CheckCircle2, MinusCircle, XCircle } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import type { ProblemConfiguration, Timetable } from '@/types'

/**
 * Shows the backend validator's verdict for one timetable. The conflict messages come from
 * the API as they are; the frontend does not check any constraint itself.
 */
export default function ValidationPanel({ config, timetable }: { config: ProblemConfiguration; timetable: Timetable }) {
  const enabled = config.constraints.filter((c) => c.enabled)
  const disabled = config.constraints.filter((c) => !c.enabled)
  return (
    <Card>
      <CardHeader title="Constraint validation" subtitle="Checked by the backend validator"
        action={<Badge tone={timetable.valid ? 'actual' : 'demo'}>{timetable.valid ? 'Valid schedule' : 'Invalid'}</Badge>} />
      <div className="space-y-4 p-5 text-sm">
        {timetable.valid ? (
          <p className="flex gap-2.5 text-success">
            <CheckCircle2 className="mt-0.5 size-4 shrink-0" />
            <span>No enabled constraint is violated.</span>
          </p>
        ) : (
          <div>
            <p className="flex gap-2.5 font-medium text-danger">
              <XCircle className="mt-0.5 size-4 shrink-0" />
              <span>{timetable.conflicts.length} conflict{timetable.conflicts.length === 1 ? '' : 's'}</span>
            </p>
            <ul className="mt-2 space-y-1 pl-6 text-xs text-danger">
              {timetable.conflicts.map((c) => <li key={c}>{c}</li>)}
            </ul>
          </div>
        )}

        <div className="border-t border-line pt-3">
          <p className="text-xs font-medium text-muted">Constraints checked for this run</p>
          <ul className="mt-1.5 space-y-1 text-xs">
            {enabled.map((c) => <li key={c.id}>{c.label}</li>)}
            {disabled.map((c) => (
              <li key={c.id} className="flex items-center gap-1.5 text-muted">
                <MinusCircle className="size-3.5 shrink-0" />{c.label} · disabled
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Card>
  )
}
