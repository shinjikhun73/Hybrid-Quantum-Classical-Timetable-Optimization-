import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, CardHeader } from '@/components/shared/Card'
import { algorithmMeta, ALGORITHMS, isQuantum, isSimulatedAlgorithm } from '@/lib/algorithms'
import { axis, grid, tip } from '@/lib/chartTheme'
import { fmt } from '@/lib/utils'
import type { AlgorithmKey, AlgorithmResult } from '@/types'

type Results = Partial<Record<AlgorithmKey, AlgorithmResult>>
const rows = (res: Results) => ALGORITHMS.filter((a) => res[a]).map((a) => ({ key: a, name: algorithmMeta[a].label, color: algorithmMeta[a].color, r: res[a]! }))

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
    <Frame title="Execution time" subtitle="Wall-clock time in milliseconds; quantum results are simulated" note="The Grover figure includes classical simulation overhead and says nothing about quantum hardware speed.">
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
  const truth = res['brute-force']?.validSchedules ?? res.backtracking?.validSchedules
  const data = rows(res).map((x) => ({ name: x.name, v: x.r.validSchedules, color: x.color }))
  return (
    <Frame title="Valid schedule discovery" subtitle="Distinct valid schedules each algorithm reported"
      note="Classical algorithms enumerate all valid schedules. Grover reports the distinct valid states that appeared in its measurements, which can be fewer than exist.">
      <BarFrame data={data} tooltip={(p) => [fmt(p.v), 'Valid schedules']}>
        <Bar dataKey="v" radius={[6, 6, 0, 0]} maxBarSize={56}>{data.map((d) => <Cell key={d.name} fill={d.color} />)}</Bar>
        {truth !== undefined && <ReferenceLine y={truth} stroke="#16A36A" strokeDasharray="4 4" label={{ value: `Exhaustive total: ${truth}`, fontSize: 11, fill: '#16A36A', position: 'insideTopRight' }} />}
      </BarFrame>
    </Frame>
  )
}

export function SuccessChart({ res }: { res: Results }) {
  const g = res.grover
  if (!g) return <Frame title="Quantum measurement success" subtitle="Probability of measuring a valid schedule"><p className="text-sm text-muted">No Grover result in this experiment.</p></Frame>
  const measured = isQuantum(g) ? g.measuredSuccessRate : undefined
  const data = [
    { name: 'Theoretical', v: (g.successProbability ?? 0) * 100, color: '#8065E8' },
    ...(measured !== undefined ? [{ name: 'Measured', v: measured * 100, color: '#16A36A' }] : []),
  ]
  return (
    <Frame title="Quantum measurement success" subtitle={`Probability of measuring a valid schedule after ${g.iterations ?? '?'} iterations`}
      note={measured === undefined ? 'No measured shot data is stored for this experiment, so only the theoretical value is shown.' : 'Measured is the share of shots that decoded to a valid schedule.'}>
      <BarFrame data={data} unit="%" tooltip={(p) => [`${p.v.toFixed(1)}%`, p.name]}>
        <Bar dataKey="v" radius={[6, 6, 0, 0]} maxBarSize={72}>{data.map((d) => <Cell key={d.name} fill={d.color} />)}</Bar>
      </BarFrame>
    </Frame>
  )
}
