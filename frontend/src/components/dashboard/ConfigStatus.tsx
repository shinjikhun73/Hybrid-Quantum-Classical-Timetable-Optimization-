import { CheckCircle2, CircleAlert } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { qubitsNeeded } from '@/lib/scheduling'
import { useConfigurationStore } from '@/stores/configurationStore'

export default function ConfigStatus() {
  const { config, isSample } = useConfigurationStore()
  const checks = [
    { ok: config.courses.length > 0, label: 'Courses defined' },
    { ok: config.courses.every((c) => config.lecturers.some((l) => l.id === c.lecturerId)), label: 'Every course has a lecturer' },
    { ok: config.classrooms.length > 0, label: 'Classrooms defined' },
    { ok: config.timeSlots.length > 0, label: 'Time slots defined' },
    { ok: config.constraints.some((c) => c.enabled), label: 'Constraints enabled' },
  ]
  return (
    <Card>
      <CardHeader title="Project configuration" action={<Badge tone={isSample ? 'demo' : 'primary'}>{isSample ? 'Sample dataset' : 'Custom'}</Badge>} />
      <ul className="space-y-2.5 p-5 text-sm">
        {checks.map((c) => (
          <li key={c.label} className="flex items-center gap-2">
            {c.ok ? <CheckCircle2 className="size-4 text-success" /> : <CircleAlert className="size-4 text-warning" />}
            <span className={c.ok ? '' : 'text-muted'}>{c.label}</span>
          </li>
        ))}
        <li className="flex justify-between border-t border-line pt-3 text-xs text-muted">
          <span>Binary variables / qubits</span><span className="font-medium text-ink">{qubitsNeeded(config)}</span>
        </li>
      </ul>
    </Card>
  )
}
