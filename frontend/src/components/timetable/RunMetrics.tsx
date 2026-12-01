import { Card } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { algorithmMeta } from '@/lib/algorithms'
import { fmt } from '@/lib/utils'
import type { GeneratorRun, QuantumResult } from '@/types'

const SOURCE = { backend: { tone: 'actual', label: 'Backend result' } } as const

export default function RunMetrics({ run }: { run: GeneratorRun }) {
  const r = run.result
  const q = run.algorithm === 'grover' ? (r as QuantumResult) : null
  const stats: [string, string, string?][] = [
    ['Execution time', `${r.executionMs.toFixed(r.executionMs < 10 ? 2 : 1)} ms`],
    [algorithmMeta[run.algorithm].effortLabel, fmt(r.effort), 'Not comparable across algorithms'],
    ['Valid schedules', fmt(run.totalValid), q ? 'Distinct valid states measured' : run.timetables.length < run.totalValid ? `First ${fmt(run.timetables.length)} stored` : undefined],
  ]
  if (!q && r.firstValidEffort != null) {
    stats.push(['First valid found at', fmt(r.firstValidEffort), `${r.effortUnit} until the first valid schedule`])
  }
  if (q) {
    stats.push(['Success probability', `${((r.successProbability ?? 0) * 100).toFixed(1)}%`, `Measured: ${((q.measuredSuccessRate ?? 0) * 100).toFixed(1)}% of ${fmt(q.shots)} shots`])
    stats.push(['Grover iterations', String(q.iterations), `Optimal: ${q.optimalIterations} · ${fmt(q.markedStates ?? 0)} of ${fmt(q.totalStates ?? 0)} states marked`])
  }
  const src = SOURCE[run.source]
  return (
    <Card className="p-5">
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <h3 className="text-sm font-semibold">{algorithmMeta[run.algorithm].label}</h3>
        <Badge tone={src.tone}>{src.label}</Badge>
        <span className="text-xs text-muted">Finished {new Date(run.finishedAt).toLocaleTimeString('en-GB')}</span>
      </div>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-5">
        {stats.map(([k, v, hint]) => (
          <div key={k}>
            <p className="text-xs text-muted">{k}</p>
            <p className="text-xl font-semibold tracking-tight">{v}</p>
            {hint && <p className="text-[11px] text-muted">{hint}</p>}
          </div>
        ))}
      </div>
      {run.notes.length > 0 && <ul className="mt-4 space-y-1 border-t border-line pt-3 text-xs text-muted">{run.notes.map((n) => <li key={n}>• {n}</li>)}</ul>}
    </Card>
  )
}
