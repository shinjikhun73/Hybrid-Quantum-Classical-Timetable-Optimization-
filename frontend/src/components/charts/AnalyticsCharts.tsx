import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts'
import { algorithmMeta, ALGORITHMS, isQuantum, isSimulatedAlgorithm } from '@/lib/algorithms'
import { axis, grid, tip } from '@/lib/chartTheme'
import type { Experiment, QuantumResult } from '@/types'

const asc = (xs: Experiment[]) => [...xs].sort((a, b) => a.createdAt.localeCompare(b.createdAt))
const H = 240
const Empty = ({ text }: { text: string }) => <p className="flex h-[240px] items-center justify-center rounded-lg bg-surface px-6 text-center text-sm text-muted">{text}</p>

export function TrendChart({ exps }: { exps: Experiment[] }) {
  const data = asc(exps).slice(-20).map((e) => {
    const row: Record<string, string | number> = { name: e.id }
    ALGORITHMS.forEach((a) => { const r = e.results.find((x) => x.algorithm === a); if (r) row[a] = Number(r.executionMs.toFixed(2)) })
    return row
  })
  if (data.length < 2) return <Empty text="At least two experiments are needed to show a trend." />
  return (
    <ResponsiveContainer width="100%" height={H}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={grid} vertical={false} />
        <XAxis dataKey="name" tick={axis} axisLine={false} tickLine={false} />
        <YAxis tick={axis} axisLine={false} tickLine={false} unit=" ms" />
        <Tooltip contentStyle={tip} formatter={(v, n) => [`${v} ms`, isSimulatedAlgorithm(n as keyof typeof algorithmMeta) ? 'Simulated execution time' : 'Execution time']} />
        <Legend formatter={(n) => algorithmMeta[n as keyof typeof algorithmMeta].label} wrapperStyle={{ fontSize: 12 }} />
        {ALGORITHMS.map((a) => <Line key={a} dataKey={a} stroke={algorithmMeta[a].color} strokeWidth={2} dot={{ r: 3 }} connectNulls />)}
      </LineChart>
    </ResponsiveContainer>
  )
}

export function AvgTimeChart({ exps }: { exps: Experiment[] }) {
  const data = ALGORITHMS.map((a) => {
    const xs = exps.flatMap((e) => e.results.filter((r) => r.algorithm === a))
    return { name: algorithmMeta[a].label, algorithm: a, v: xs.length ? Number((xs.reduce((s, r) => s + r.executionMs, 0) / xs.length).toFixed(2)) : 0, n: xs.length, color: algorithmMeta[a].color }
  }).filter((d) => d.n > 0)
  if (!data.length) return <Empty text="No results to average yet." />
  return (
    <ResponsiveContainer width="100%" height={H}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={grid} vertical={false} />
        <XAxis dataKey="name" tick={axis} axisLine={false} tickLine={false} />
        <YAxis tick={axis} axisLine={false} tickLine={false} unit=" ms" />
        <Tooltip cursor={{ fill: '#F7F9FC' }} contentStyle={tip} formatter={(_v, _n, p) => [`${p.payload.v} ms average over ${p.payload.n} run${p.payload.n > 1 ? 's' : ''}`, isSimulatedAlgorithm(p.payload.algorithm) ? 'Simulated execution time' : 'Execution time']} />
        <Bar dataKey="v" radius={[6, 6, 0, 0]} maxBarSize={56}>{data.map((d) => <Cell key={d.name} fill={d.color} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function ValidShareChart({ exps }: { exps: Experiment[] }) {
  const data = asc(exps).slice(-12).flatMap((e) => {
    const classical = e.results.find((r) => r.algorithm !== 'grover')
    const g = e.results.find((r) => r.algorithm === 'grover')
    if (!classical && !g) return []
    return [{
      name: e.id,
      space: classical && e.searchSpace ? Number(((classical.validSchedules / e.searchSpace) * 100).toFixed(2)) : undefined,
      grover: g && isQuantum(g) && g.measuredSuccessRate !== undefined ? Number((g.measuredSuccessRate * 100).toFixed(1)) : undefined,
    }]
  })
  if (!data.length) return <Empty text="No experiments to chart." />
  return (
    <ResponsiveContainer width="100%" height={H}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -8, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={grid} vertical={false} />
        <XAxis dataKey="name" tick={axis} axisLine={false} tickLine={false} />
        <YAxis tick={axis} axisLine={false} tickLine={false} unit="%" />
        <Tooltip cursor={{ fill: '#F7F9FC' }} contentStyle={tip} formatter={(v, n) => [`${v}%`, n]} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        <Bar dataKey="space" name="Valid share of search space" fill="#315FE8" radius={[4, 4, 0, 0]} />
        <Bar dataKey="grover" name="Valid share of Grover measurements" fill="#8065E8" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  )
}

export function IterationChart({ exps }: { exps: Experiment[] }) {
  const pts = exps.flatMap((e) => e.results.filter((r) => r.algorithm === 'grover' && r.iterations !== undefined).map((r) => ({
    k: r.iterations!, theoretical: Number(((r.successProbability ?? 0) * 100).toFixed(1)),
    measured: isQuantum(r) && r.measuredSuccessRate !== undefined ? Number((r.measuredSuccessRate * 100).toFixed(1)) : undefined,
  }))).sort((a, b) => a.k - b.k)
  if (pts.length < 2) return <Empty text="Run Grover with different iteration counts, or use the iteration sweep, to see how success varies." />
  return (
    <ResponsiveContainer width="100%" height={H}>
      <ScatterChart margin={{ top: 8, right: 12, left: -8, bottom: 28 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={grid} />
        <XAxis type="number" dataKey="k" name="Iterations" tick={axis} axisLine={false} tickLine={false} allowDecimals={false} label={{ value: 'Grover iterations', position: 'insideBottom', offset: -8, fontSize: 11, fill: '#64748B' }} />
        <YAxis type="number" dataKey="theoretical" domain={[0, 100]} tick={axis} axisLine={false} tickLine={false} unit="%" />
        <Tooltip contentStyle={tip} formatter={(v, n) => [`${v}%`, n]} />
        <Legend wrapperStyle={{ fontSize: 12, paddingTop: 16 }} />
        <Scatter name="Theoretical" data={pts} fill="#8065E8" line={{ stroke: '#8065E8' }} />
        <Scatter name="Measured" data={pts.filter((p) => p.measured !== undefined).map((p) => ({ k: p.k, theoretical: p.measured }))} fill="#16A36A" />
      </ScatterChart>
    </ResponsiveContainer>
  )
}

export function DistributionChart({ result }: { result: QuantumResult | undefined }) {
  if (!result) return <Empty text="No experiment with stored measurement data. Run a quantum simulation first." />
  const data = result.measurements.slice(0, 16).map((m) => ({ bits: m.bitstring, count: m.count, valid: m.valid, p: m.probability }))
  return (
    <ResponsiveContainer width="100%" height={H + 40}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -8, bottom: 40 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={grid} vertical={false} />
        <XAxis dataKey="bits" tick={{ ...axis, fontFamily: 'ui-monospace, monospace' }} angle={-60} textAnchor="end" interval={0} axisLine={false} tickLine={false} />
        <YAxis tick={axis} axisLine={false} tickLine={false} />
        <Tooltip cursor={{ fill: '#F7F9FC' }} contentStyle={tip} formatter={(_v, _n, p) => [`${p.payload.count} shots · ${(p.payload.p * 100).toFixed(2)}%`, p.payload.valid ? 'Valid' : 'Invalid']} labelFormatter={(l) => `|${l}⟩`} />
        <Bar dataKey="count" radius={[4, 4, 0, 0]}>{data.map((d) => <Cell key={d.bits} fill={d.valid ? '#16A36A' : '#B8C2D4'} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
