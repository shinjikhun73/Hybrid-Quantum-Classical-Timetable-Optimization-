import { Card, CardHeader } from '@/components/shared/Card'
import { algorithmMeta, ALGORITHMS, isQuantum, isSimulatedAlgorithm } from '@/lib/algorithms'
import { fmt } from '@/lib/utils'
import type { AlgorithmKey, AlgorithmResult } from '@/types'

type Results = Partial<Record<AlgorithmKey, AlgorithmResult>>
const NA = <span className="text-muted">n/a</span>

export default function ComparisonTable({ res }: { res: Results }) {
  const lines: [string, (a: AlgorithmKey, r: AlgorithmResult) => React.ReactNode][] = [
    ['Valid schedules found', (_a, r) => fmt(r.validSchedules)],
    ['Execution time', (a, r) => `${r.executionMs.toFixed(2)} ms${isSimulatedAlgorithm(a) ? ' (simulated)' : ''}`],
    ['Search effort', (_a, r) => fmt(r.effort)],
    ['Effort to first valid', (a, r) => (a !== 'grover' && r.firstValidEffort != null ? fmt(r.firstValidEffort) : NA)],
    ['Effort is counted as', (_a, r) => <span className="font-medium">{r.effortUnit}</span>],
    ['Success probability', (a, r) => (a === 'grover' && r.successProbability !== undefined ? `${(r.successProbability * 100).toFixed(1)}% (theoretical)${isQuantum(r) && r.measuredSuccessRate !== undefined ? ` · ${(r.measuredSuccessRate * 100).toFixed(1)}% measured` : ''}` : 'Deterministic')],
    ['Oracle queries', (a, r) => (a === 'grover' ? fmt(r.effort) : NA)],
    ['Iteration count', (a, r) => (a === 'grover' && r.iterations !== undefined ? r.iterations : NA)],
  ]
  return (
    <Card>
      <CardHeader title="Detailed comparison" />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="bg-surface text-xs text-muted"><tr><th className="px-5 py-2.5 font-medium">Metric</th>{ALGORITHMS.map((a) => <th key={a} className="px-4 py-2.5 font-medium"><span className="mr-2 inline-block size-2 rounded-full" style={{ background: algorithmMeta[a].color }} />{algorithmMeta[a].label}</th>)}</tr></thead>
          <tbody>
            {lines.map(([label, f]) => (
              <tr key={label} className="border-t border-line">
                <td className="px-5 py-3 text-muted">{label}</td>
                {ALGORITHMS.map((a) => <td key={a} className="px-4 py-3">{res[a] ? f(a, res[a]!) : NA}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
