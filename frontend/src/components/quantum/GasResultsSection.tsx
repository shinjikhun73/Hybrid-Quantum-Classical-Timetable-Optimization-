import { BarChart3, Atom, Loader2 } from 'lucide-react'
import { Bar, CartesianGrid, Cell, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import EmptyState from '@/components/shared/EmptyState'
import TimetableGrid from '@/components/timetable/TimetableGrid'
import { fmt } from '@/lib/utils'
import type { GasResult, GasRoundResult, GeneratorRun, ProblemConfiguration } from '@/types'

const axis = { fontSize: 11, fill: '#64748B' }
const tip = { borderRadius: 8, border: '1px solid #E5EAF2', fontSize: 12 }

export default function GasResultsSection({ config, run, stale, pending, error, selectedRound, onSelectRound, onSelectBits }: {
  config: ProblemConfiguration
  run?: GeneratorRun
  stale: boolean
  pending: boolean
  error: string | null
  selectedRound?: GasRoundResult
  onSelectRound: (round: number) => void
  onSelectBits: (bits: string) => void
}) {
  if (!run) return (
    <Card>
      <CardHeader title="D · GAS results" />
      {pending ? (
        <p role="status" className="flex items-center gap-2 p-5 text-sm text-muted"><Loader2 className="size-4 animate-spin" />GAS is running. Results will appear here when the solver finishes.</p>
      ) : error ? (
        <p role="alert" className="m-5 rounded-lg border border-[#F2C4C4] bg-[#FDF3F3] px-3 py-2 text-sm text-[#9B3030]">{error}</p>
      ) : (
        <EmptyState icon={Atom} title="No GAS run yet" text="Configure the stopping rule and run Grover Adaptive Search to inspect its adaptive rounds and best timetable." />
      )}
    </Card>
  )

  const result = run.result as GasResult
  const validTimetable = run.timetables.find((timetable) => timetable.valid)
  const chartData = result.rounds.map((round) => ({ ...round }))
  const rounds = result.rounds

  return (
    <Card>
      <CardHeader title="D · GAS results" subtitle={`${result.circuitRuns} circuit rounds · ${fmt(result.effort)} total oracle calls`}
        action={<Badge tone="actual">Backend · GAS</Badge>} />
      <div className="space-y-6 p-5">
        {pending && <p role="status" className="flex items-center gap-2 rounded-lg bg-surface px-3 py-2 text-sm text-muted"><Loader2 className="size-4 animate-spin" />A new GAS run is in progress; the previous result remains visible until it finishes.</p>}
        {error && <p role="alert" className="rounded-lg border border-[#F2C4C4] bg-[#FDF3F3] px-3 py-2 text-sm text-[#9B3030]">The latest GAS run failed: {error}</p>}
        {stale && <p className="rounded-lg border border-[#F6DFB2] bg-[#FFF9EC] px-3 py-2 text-sm text-[#7A5210]">The problem configuration changed after this run. Run GAS again to refresh the results.</p>}
        <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
          <div><p className="text-xs text-muted">Best cost</p><p className="text-xl font-semibold tracking-tight">{result.bestCost == null ? '—' : fmt(result.bestCost)}</p></div>
          <div><p className="text-xs text-muted">Valid timetable</p><p className="text-xl font-semibold tracking-tight">{run.totalValid > 0 ? 'Found' : 'Not found'}</p><p className="text-[11px] text-muted">{result.penalty == null ? '' : `Valid when cost < ${fmt(result.penalty)}`}</p></div>
          <div><p className="text-xs text-muted">Circuit rounds</p><p className="text-xl font-semibold tracking-tight">{fmt(result.circuitRuns)}</p><p className="text-[11px] text-muted">One measurement per round</p></div>
          <div><p className="text-xs text-muted">Oracle calls</p><p className="text-xl font-semibold tracking-tight">{fmt(result.effort)}</p><p className="text-[11px] text-muted">{result.dataQubits} data · {result.costQubits} cost qubits</p></div>
          <div><p className="text-xs text-muted">Simulated time</p><p className="text-xl font-semibold tracking-tight">{fmt(result.executionMs)} ms</p></div>
        </div>

        {chartData.length > 0 && (
          <div>
            <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold"><BarChart3 className="size-4 text-quantum" />Cost and threshold by round</h3>
            <ResponsiveContainer width="100%" height={260}>
              <ComposedChart data={chartData} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF2" />
                <XAxis dataKey="round" tick={axis} axisLine={false} tickLine={false} label={{ value: 'GAS round', position: 'insideBottom', offset: -2, fontSize: 11, fill: '#64748B' }} height={36} />
                <YAxis tick={axis} allowDecimals={false} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={tip} formatter={(value, name) => [fmt(Number(value)), name === 'cost' ? 'Measured cost' : 'Threshold y']} labelFormatter={(round) => `Round ${round}`} />
                <Bar dataKey="cost" name="Measured cost" radius={[4, 4, 0, 0]}>
                  {chartData.map((round) => <Cell key={round.round} fill={round.improved ? '#16A36A' : '#B8C2D4'} />)}
                </Bar>
                <Line dataKey="threshold" name="Threshold y" type="stepAfter" stroke="#8065E8" strokeWidth={2} dot={{ r: 3 }} />
              </ComposedChart>
            </ResponsiveContainer>
            <p className="text-xs text-muted">Green bars mark rounds that found a lower cost. The purple line is the threshold used by the oracle in each round.</p>
          </div>
        )}

        <div>
          <h3 className="mb-2 text-sm font-semibold">Adaptive round history</h3>
          <div className="max-h-80 overflow-auto rounded-lg border border-line">
            <table className="w-full min-w-[720px] text-left text-xs">
              <thead className="sticky top-0 bg-surface text-muted">
                <tr>{['Round', 'Threshold y', 'Iterations k', 'Measured cost', 'Result', 'Oracle calls so far', 'Bitstring'].map((heading) => <th key={heading} className="px-3 py-2 font-medium">{heading}</th>)}</tr>
              </thead>
              <tbody>
                {rounds.map((round) => (
                  <tr key={round.round} className={`border-t border-line ${selectedRound?.round === round.round ? 'bg-primary-soft' : 'hover:bg-surface'}`}>
                    <td className="px-3 py-2"><button type="button" className="font-semibold text-quantum hover:underline" onClick={() => { onSelectRound(round.round); onSelectBits(round.bitstring) }}>Round {round.round}</button></td>
                    <td className="px-3 py-2">{fmt(round.threshold)}</td>
                    <td className="px-3 py-2">{round.iterations}</td>
                    <td className="px-3 py-2">{fmt(round.cost)}</td>
                    <td className="px-3 py-2"><Badge tone={round.improved ? 'actual' : 'neutral'}>{round.improved ? 'Improved' : 'No improvement'}</Badge></td>
                    <td className="px-3 py-2">{fmt(round.oracleCalls)}</td>
                    <td className="px-3 py-2 font-mono">{round.bitstring}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-2 text-xs text-muted">Select a round to inspect its circuit. The cost is checked classically after each one-shot measurement.</p>
        </div>

        <div>
          <h3 className="mb-2 text-sm font-semibold">Best timetable</h3>
          {validTimetable ? <TimetableGrid config={config} timetable={validTimetable} /> : (
            <p className="rounded-lg bg-surface p-4 text-sm text-muted">No valid timetable was found in this run. GAS ended after exhausting its first-feasible search budget; try a different seed or a smaller problem.</p>
          )}
        </div>
      </div>
    </Card>
  )
}
