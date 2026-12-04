import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { algorithmMeta, isSimulatedAlgorithm } from '@/lib/algorithms'
import type { Experiment } from '@/types'

export default function ExecutionTimeChart({ experiment }: { experiment: Experiment }) {
  const data = experiment.results.map((r) => ({ name: algorithmMeta[r.algorithm].label, algorithm: r.algorithm, ms: r.executionMs, color: algorithmMeta[r.algorithm].color }))
  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF2" vertical={false} />
        <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#64748B' }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fontSize: 12, fill: '#64748B' }} axisLine={false} tickLine={false} unit=" ms" />
        <Tooltip cursor={{ fill: '#F7F9FC' }} contentStyle={{ borderRadius: 8, border: '1px solid #E5EAF2', fontSize: 12 }} formatter={(v, _name, p) => [`${v} ms`, isSimulatedAlgorithm(p.payload.algorithm) ? 'Simulated execution time' : 'Execution time']} />
        <Bar dataKey="ms" radius={[6, 6, 0, 0]} maxBarSize={56}>
          {data.map((d) => <Cell key={d.name} fill={d.color} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
