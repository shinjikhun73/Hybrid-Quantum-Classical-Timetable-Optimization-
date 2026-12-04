import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { useValidatedTimetable } from '@/hooks/useValidatedTimetable'
import ValidationPanel from './ValidationPanel'
import TimetableGrid from './TimetableGrid'
import type { ProblemConfiguration } from '@/types'

/** Lets users assemble an arbitrary assignment and have the backend validate it. */
export default function ManualCheck({ config }: { config: ProblemConfiguration }) {
  const [picks, setPicks] = useState<string[]>([])
  useEffect(() => { setPicks(config.courses.map(() => config.timeSlots[0]?.id ?? '')) }, [config.courses.length, config.timeSlots.length])
  const complete = picks.length === config.courses.length && config.courses.length > 0
  const { timetable, checking, error } = useValidatedTimetable(config, complete ? picks : null, 'MANUAL')

  const badge = () => {
    if (checking) return <Badge tone="neutral">Checking…</Badge>
    if (!timetable) return null
    if (timetable.valid) return <Badge tone="actual">Valid</Badge>
    return <Badge tone="demo">{timetable.conflicts.length} conflict{timetable.conflicts.length === 1 ? '' : 's'}</Badge>
  }

  return (
    <Card>
      <CardHeader title="Check a custom assignment" subtitle="Pick a slot per course; the backend validator answers." action={badge()} />
      {!complete ? <p className="p-5 text-sm text-muted">Add courses and time slots in Problem Configuration first.</p> : (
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
            {error && <p className="rounded-lg border border-[#F2C4C4] bg-[#FDF3F3] px-3 py-2 text-sm text-[#9B3030]">{error}</p>}
            {!timetable ? (
              <p className="flex items-center gap-2 p-5 text-sm text-muted"><Loader2 className="size-4 animate-spin" />Validating with the backend…</p>
            ) : (
              <>
                <TimetableGrid config={config} timetable={timetable} />
                <ValidationPanel config={config} timetable={timetable} />
              </>
            )}
          </div>
        </div>
      )}
    </Card>
  )
}
