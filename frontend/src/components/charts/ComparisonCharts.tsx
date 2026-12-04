import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, CardHeader } from '@/components/shared/Card'
import { algorithmMeta, COMPARISON_ALGORITHMS, isGasResult, isQaoaResult, isSimulatedAlgorithm } from '@/lib/algorithms'
import { axis, grid, tip } from '@/lib/chartTheme'
import { fmt } from '@/lib/utils'
import type { AlgorithmKey, AlgorithmResult } from '@/types'

type Results = Partial<Record<AlgorithmKey, AlgorithmResult>>
const rows = (res: Results) => COMPARISON_ALGORITHMS.filter((a) => res[a]).map((a) => ({ key: a, name: algorithmMeta[a].label, color: algorithmMeta[a].color, r: res[a]! }))

function Frame({ title, subtitle, children, note }: { title: string; subtitle: string; children: React.ReactNode; note?: React.ReactNode }) {
  return <Card><CardHeader title={title} subtitle={subtitle} /><div className="p-5">{children}{note && <div className="mt-3 text-xs text-muted">{note}</div>}</div></Card>
}
const BarFrame = ({ data, unit, tooltip, children }: { data: object[]; unit?: string; tooltip: (p: any) => [string, string]; children: React.ReactNode }) => (
  <ResponsiveContainer width="100%" height={230}>
    <BarChart data={data} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}>
      <CartesianGrid strokeDasharray="3 3" stroke={grid} vertical={false} />
      <XAxis dataKey="name" tick={axis} axisLine={false} tickLine={false} />
      <YAxis tick={axis} axisLine={false} tickLine={false} unit={unit} />
      <Tooltip cursor={{ fill: '#F7F9FC' }} contentStyle={tip} formatter={(_v, _n, p) => tooltip(p.payload)} />
      {children}
    </BarChart>
  </ResponsiveContainer>
)

export function TimeChart({ res }: { res: Results }) {
  const data = rows(res).map((x) => ({ name: x.name, algorithm: x.key, v: Number(x.r.executionMs.toFixed(2)), color: x.color }))
  return (
    <Frame title="Execution time" subtitle="Wall-clock time in milliseconds; GAS and QAOA timings are simulated" note="Quantum timings include classical simulator overhead and do not predict quantum-hardware performance.">
      <BarFrame data={data} unit=" ms" tooltip={(p) => [`${p.v} ms`, isSimulatedAlgorithm(p.algorithm) ? 'Simulated execution time' : 'Execution time']}><Bar dataKey="v" radius={[6, 6, 0, 0]} maxBarSize={56}>{data.map((d) => <Cell key={d.name} fill={d.color} />)}</Bar></BarFrame>
    </Frame>
  )
}

export function EffortChart({ res }: { res: Results }) {
  const list = rows(res)
  const data = list.map((x) => ({ name: x.name, v: x.r.effort, unit: x.r.effortUnit, color: x.color }))
  return (
    <Frame title="Search effort" subtitle="Each bar counts a different kind of operation"
      note={<ul className="space-y-0.5">{data.map((d) => <li key={d.name}><span className="font-medium text-ink">{d.name}:</span> {fmt(d.v)} {d.unit}</li>)}<li className="pt-1">Units differ, so these bars are not a like-for-like comparison.</li></ul>}>
      <BarFrame data={data} tooltip={(p) => [`${fmt(p.v)} ${p.unit}`, 'Effort']}><Bar dataKey="v" radius={[6, 6, 0, 0]} maxBarSize={56}>{data.map((d) => <Cell key={d.name} fill={d.color} />)}</Bar></BarFrame>
    </Frame>
  )
}

export function DiscoveryChart({ res }: { res: Results }) {
  const truth = res['brute-force']?.validSchedules
  const data = rows(res).map((x) => ({ name: x.name, v: x.r.validSchedules, color: x.color }))
  return (
    <Frame title="Valid schedule discovery" subtitle="Distinct valid schedules each algorithm reported"
      note="Brute Force provides the exhaustive count. GAS and QAOA are heuristic samplers and may report fewer valid schedules than exist.">
      <BarFrame data={data} tooltip={(p) => [fmt(p.v), 'Valid schedules']}>
        <Bar dataKey="v" radius={[6, 6, 0, 0]} maxBarSize={56}>{data.map((d) => <Cell key={d.name} fill={d.color} />)}</Bar>
        {truth !== undefined && <ReferenceLine y={truth} stroke="#16A36A" strokeDasharray="4 4" label={{ value: `Exhaustive total: ${truth}`, fontSize: 11, fill: '#16A36A', position: 'insideTopRight' }} />}
      </BarFrame>
    </Frame>
  )
}

export function OutcomeChart({ res }: { res: Results }) {
  const gas = isGasResult(res.gas) ? res.gas : undefined
  const qaoa = isQaoaResult(res.qaoa) ? res.qaoa : undefined
  return (
    <Frame title="Quantum solver outcomes" subtitle="GAS and QAOA quality indicators" note="These stochastic solver outputs are not directly comparable to exhaustive classical counts.">
      {!gas && !qaoa ? <p className="text-sm text-muted">No GAS or QAOA result is available in this experiment.</p> : (
        <div className="grid gap-4 sm:grid-cols-2">
          {gas && (
            <div className="rounded-lg bg-surface p-4">
              <h3 className="text-sm font-semibold">{algorithmMeta.gas.label}</h3>
              <dl className="mt-2 space-y-1.5 text-xs">
                <div className="flex justify-between"><dt className="text-muted">Valid timetable found</dt><dd className="font-medium">{gas.validSchedules > 0 ? 'Yes' : 'No'}</dd></div>
                <div className="flex justify-between"><dt className="text-muted">Best cost</dt><dd className="font-medium">{gas.bestCost ?? 'n/a'}</dd></div>
                <div className="flex justify-between"><dt className="text-muted">Improving rounds</dt><dd className="font-medium">{gas.rounds.filter((round) => round.improved).length} / {gas.circuitRuns}</dd></div>
              </dl>
            </div>
          )}
          {qaoa && (
            <div className="rounded-lg bg-surface p-4">
              <h3 className="text-sm font-semibold">{algorithmMeta.qaoa.label}</h3>
              <dl className="mt-2 space-y-1.5 text-xs">
                <div className="flex justify-between"><dt className="text-muted">Valid rate</dt><dd className="font-medium">{(qaoa.validRate * 100).toFixed(1)}%</dd></div>
                <div className="flex justify-between"><dt className="text-muted">Expected cost</dt><dd className="font-medium">{qaoa.expectedCost.toFixed(2)}</dd></div>
                <div className="flex justify-between"><dt className="text-muted">Layers</dt><dd className="font-medium">{qaoa.layers}</dd></div>
              </dl>
            </div>
          )}
        </div>
      )}
    </Frame>
  )
}
