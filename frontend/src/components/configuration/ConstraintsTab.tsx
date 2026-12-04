import { Card } from '@/components/shared/Card'
import { toast } from '@/stores/toastStore'
import { useConfigurationStore } from '@/stores/configurationStore'
import { cn } from '@/lib/utils'

export default function ConstraintsTab() {
  const { config, toggleConstraint } = useConfigurationStore()
  const studentGroupCount = config.studentGroups?.length ?? 0
  return (
    <Card>
      <ul className="divide-y divide-line">
        {config.constraints.map((c) => (
          <li key={c.id} className="flex items-center justify-between gap-4 p-4">
            <div>
              <p className="text-sm font-medium">{c.label}</p>
              <p className="text-xs text-muted">{c.description}</p>
              {c.id === 'student_conflict' && (
                <p className="mt-1 text-xs text-muted">
                  Applies to {studentGroupCount} student group{studentGroupCount === 1 ? '' : 's'}; manage memberships in the Student groups tab.
                </p>
              )}
            </div>
            <button role="switch" aria-checked={c.enabled} aria-label={`${c.enabled ? 'Disable' : 'Enable'} ${c.label}`}
              onClick={() => { toggleConstraint(c.id); toast.info(`${c.label} ${c.enabled ? 'disabled' : 'enabled'}`) }}
              className={cn('relative h-6 w-11 shrink-0 rounded-full transition-colors', c.enabled ? 'bg-primary' : 'bg-line')}>
              <span className={cn('absolute top-0.5 size-5 rounded-full bg-white shadow transition-all', c.enabled ? 'left-[22px]' : 'left-0.5')} />
            </button>
          </li>
        ))}
      </ul>
      <p className="border-t border-line px-4 py-3 text-xs text-muted">Constraints are applied by every solver and by the validator. Disabling one enlarges the set of schedules considered valid.</p>
    </Card>
  )
}
