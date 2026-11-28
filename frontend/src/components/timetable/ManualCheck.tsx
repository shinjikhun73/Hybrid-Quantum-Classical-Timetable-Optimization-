import { useEffect, useMemo, useState } from 'react'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { makeTimetable } from '@/lib/solvers'
import ValidationPanel from './ValidationPanel'
import TimetableGrid from './TimetableGrid'
import type { ProblemConfiguration } from '@/types'

/** Lets users assemble an arbitrary assignment and see its conflicts highlighted. */
export default function ManualCheck({ config }: { config: ProblemConfiguration }) {
  const [picks, setPicks] = useState<string[]>([])
  useEffect(() => { setPicks(config.courses.map(() => config.timeSlots[0]?.id ?? '')) }, [config.courses.length, config.timeSlots.length])
  const timetable = useMemo(() => (picks.length === config.courses.length && config.courses.length ? makeTimetable(config, picks, 'MANUAL') : null), [config, picks])
  return (
    <Card>
      <CardHeader title="Check a custom assignment" subtitle="Pick a slot per course to see how the validator and conflict highlighting behave." action={timetable && <Badge tone={timetable.valid ? 'actual' : 'demo'}>{timetable.valid ? 'Valid' : `${timetable.conflicts.length} conflict${timetable.conflicts.length > 1 ? 's' : ''}`}</Badge>} />
      {!timetable ? <p className="p-5 text-sm text-muted">Add courses and time slots in Problem Configuration first.</p> : (
        <div className="grid gap-5 p-5 xl:grid-cols-[260px_1fr]">
          <div className="space-y-3">
            {config.courses.map((c, i) => (
              <label key={c.id} className="block text-xs font-medium">{c.id} · {c.name}
                <select value={picks[i]} onChange={(e) => setPicks(picks.map((p, j) => (j === i ? e.target.value : p)))} className="mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-primary">
                  {config.timeSlots.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                </select>
              </label>
            ))}
          </div>
          <div className="min-w-0 space-y-4">
            <TimetableGrid config={config} timetable={timetable} />
            <ValidationPanel config={config} timetable={timetable} />
          </div>
        </div>
      )}
    </Card>
  )
}
