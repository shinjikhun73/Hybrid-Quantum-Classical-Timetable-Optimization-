import { Card, CardHeader } from '@/components/shared/Card'
import { algorithmMeta, COMPARISON_ALGORITHMS, isGasResult, isQaoaResult, isSimulatedAlgorithm } from '@/lib/algorithms'
import { fmt } from '@/lib/utils'
import type { AlgorithmKey, AlgorithmResult } from '@/types'

type Results = Partial<Record<AlgorithmKey, AlgorithmResult>>
const NA = <span className="text-muted">n/a</span>

export default function ComparisonTable({ res }: { res: Results }) {
  const lines: [string, (a: AlgorithmKey, r: AlgorithmResult) => React.ReactNode][] = [
    ['Valid schedules found', (_a, r) => fmt(r.validSchedules)],
    ['Execution time', (a, r) => `${r.executionMs.toFixed(2)} ms${isSimulatedAlgorithm(a) ? ' (simulated)' : ''}`],
    ['Search effort', (_a, r) => fmt(r.effort)],
    ['Effort is counted as', (_a, r) => <span className="font-medium">{r.effortUnit}</span>],
    ['Best cost', (_a, r) => r.bestCost == null ? NA : fmt(r.bestCost)],
    ['First valid found at', (a, r) => (a === 'brute-force' || a === 'branch-and-bound') && r.firstValidEffort != null ? fmt(r.firstValidEffort) : NA],
    ['Proven optimal', (_a, r) => r.optimal == null ? NA : r.optimal ? 'Yes' : 'Not proven'],
    ['Solver details', (a, r) => {
      if (a === 'gas' && isGasResult(r)) {
        const gas = r
        return `${fmt(gas.circuitRuns)} rounds · ${fmt(gas.dataQubits)} data / ${fmt(gas.costQubits)} cost qubits`
      }
      if (a === 'qaoa' && isQaoaResult(r)) {
        const qaoa = r
        return `${qaoa.layers} layers · ${(qaoa.validRate * 100).toFixed(1)}% valid rate`
      }
      return '—'
    }],
  ]
  return (
    <Card>
      <CardHeader title="Detailed comparison" />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[800px] text-left text-sm">
          <thead className="bg-surface text-xs text-muted"><tr><th className="px-5 py-2.5 font-medium">Metric</th>{COMPARISON_ALGORITHMS.map((a) => <th key={a} className="px-4 py-2.5 font-medium"><span className="mr-2 inline-block size-2 rounded-full" style={{ background: algorithmMeta[a].color }} />{algorithmMeta[a].label}</th>)}</tr></thead>
          <tbody>
            {lines.map(([label, f]) => (
              <tr key={label} className="border-t border-line">
                <td className="px-5 py-3 text-muted">{label}</td>
                {COMPARISON_ALGORITHMS.map((a) => <td key={a} className="px-4 py-3">{res[a] ? f(a, res[a]!) : NA}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}
