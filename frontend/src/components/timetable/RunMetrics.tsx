import { Card } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { algorithmMeta, isSimulatedAlgorithm } from '@/lib/algorithms'
import { fmt } from '@/lib/utils'
import type { GasResult, GeneratorRun, QaoaResult, QuantumResult } from '@/types'

const SOURCE = { backend: { tone: 'actual', label: 'Backend result' } } as const

export default function RunMetrics({ run }: { run: GeneratorRun }) {
  const r = run.result
  const q = run.algorithm === 'grover' ? (r as QuantumResult) : null
  const gas = run.algorithm === 'gas' ? (r as GasResult) : null
  const qaoa = run.algorithm === 'qaoa' ? (r as QaoaResult) : null
  const simulated = isSimulatedAlgorithm(run.algorithm)
  const stats: [string, string, string?][] = [
    [simulated ? 'Simulated execution time' : 'Execution time', `${r.executionMs.toFixed(r.executionMs < 10 ? 2 : 1)} ms`],
    [run.algorithm === 'gas' ? 'Total oracle calls' : algorithmMeta[run.algorithm].effortLabel, fmt(r.effort), 'Not comparable across algorithms'],
    ['Valid schedules', fmt(run.totalValid), q ? 'Distinct valid states measured' : run.timetables.length < run.totalValid ? `First ${fmt(run.timetables.length)} stored` : undefined],
  ]
  if (!q && r.firstValidEffort != null) {
    stats.push(['First valid found at', fmt(r.firstValidEffort), `${r.effortUnit} until the first valid schedule`])
  }
  if (q) {
    stats.push(['Success probability', `${((r.successProbability ?? 0) * 100).toFixed(1)}%`, `Measured: ${((q.measuredSuccessRate ?? 0) * 100).toFixed(1)}% of ${fmt(q.shots)} shots`])
    stats.push(['Grover iterations', String(q.iterations), `Optimal: ${q.optimalIterations} · ${fmt(q.markedStates ?? 0)} of ${fmt(q.totalStates ?? 0)} states marked`])
  }
  if (r.bestCost != null) stats.push(['Best cost', fmt(r.bestCost)])
  if (r.optimal != null) stats.push(['Optimal', r.optimal ? 'Yes' : 'No'])
  if (r.bestBitstring) stats.push(['Best bitstring', r.bestBitstring])
  if (r.penalty != null) stats.push(['Penalty', fmt(r.penalty)])
  if (gas) stats.push(['Circuit runs', fmt(gas.circuitRuns), `${fmt(gas.dataQubits)} data qubits · ${fmt(gas.costQubits)} cost qubits`])
  if (qaoa) {
    stats.push(['Expected cost', qaoa.expectedCost.toFixed(2)])
    stats.push(['Valid rate', `${(qaoa.validRate * 100).toFixed(1)}%`])
    stats.push(['QAOA layers', String(qaoa.layers), `${fmt(qaoa.shotsPerRun)} shots/run · ${fmt(qaoa.finalShots)} final shots`])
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
      {gas && (
        <div className="mt-5 border-t border-line pt-4">
          <h4 className="mb-2 text-xs font-semibold">GAS rounds</h4>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface text-muted">
                <tr>{['Round', 'Threshold y', 'Iterations k', 'Measured cost', 'Improved', 'Oracle calls so far'].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr>
              </thead>
              <tbody>
                {gas.rounds.map((round) => (
                  <tr key={round.round} className="border-t border-line">
                    <td className="px-3 py-2">{round.round}</td>
                    <td className="px-3 py-2">{fmt(round.threshold)}</td>
                    <td className="px-3 py-2">{round.iterations}</td>
                    <td className="px-3 py-2">{fmt(round.cost)}</td>
                    <td className="px-3 py-2">{round.improved ? 'Yes' : 'No'}</td>
                    <td className="px-3 py-2">{fmt(round.oracleCalls)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {run.notes.length > 0 && <ul className="mt-4 space-y-1 border-t border-line pt-3 text-xs text-muted">{run.notes.map((n) => <li key={n}>• {n}</li>)}</ul>}
    </Card>
  )
}
