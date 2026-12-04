import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceDot, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Atom } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import EmptyState from '@/components/shared/EmptyState'
import TimetableGrid from '@/components/timetable/TimetableGrid'
import { decodeBitstring } from '@/lib/encoding'
import { theoreticalSuccess } from '@/lib/groverCurve'
import { useValidatedTimetable } from '@/hooks/useValidatedTimetable'
import { cn, fmt } from '@/lib/utils'
import type { GeneratorRun, ProblemConfiguration, QuantumResult } from '@/types'

const axis = { fontSize: 11, fill: '#64748B' }
const tip = { borderRadius: 8, border: '1px solid #E5EAF2', fontSize: 12 }

export default function ResultsSection({ config, run, stale, bits, onSelect }: { config: ProblemConfiguration; run?: GeneratorRun; stale: boolean; bits: string; onSelect: (b: string) => void }) {
  const [mode, setMode] = useState<'count' | 'probability'>('count')
  const [top, setTop] = useState(16)
  // Decoding is a display convention; the backend validator decides whether the state is valid.
  const slotIds = decodeBitstring(config, bits)
  const { timetable: tt, checking, error: validationError } = useValidatedTimetable(config, slotIds, bits)
  if (!run) return <Card><CardHeader title="D · Simulation results" /><EmptyState icon={Atom} title="No simulation has been run" text="Configure the circuit and press Run quantum simulation. No measurement data is shown until a simulation actually executes." /></Card>

  const r = run.result as QuantumResult
  const ms = r.measurements ?? []
  const validShots = ms.filter((m) => m.valid).reduce((a, m) => a + m.count, 0)
  const invalidShots = r.shots - validShots
  const data = ms.slice(0, top).map((m) => ({ bits: m.bitstring, value: mode === 'count' ? m.count : m.probability, valid: m.valid, count: m.count, probability: m.probability }))
  const M = r.markedStates ?? 0, N = r.totalStates ?? 2 ** r.qubits
  const kmax = Math.min(40, Math.max(6, (r.optimalIterations ?? 3) * 2 + 2))
  const curve = M > 0 ? Array.from({ length: kmax + 1 }, (_, k) => ({ k, p: theoreticalSuccess(M, N, k) })) : []
  const tiles: [string, string, string?][] = [
    ['Shots', fmt(r.shots)], ['Distinct states', fmt(ms.length)],
    ['Valid measurements', fmt(validShots), `${((validShots / r.shots) * 100).toFixed(1)}%`],
    ['Invalid measurements', fmt(invalidShots), `${((invalidShots / r.shots) * 100).toFixed(1)}%`],
    ['Theoretical success', `${((r.successProbability ?? 0) * 100).toFixed(1)}%`, `${r.iterations} iteration${r.iterations === 1 ? '' : 's'}`],
    ...(r.randomGuessProbability != null ? [['Random-guess baseline', `${(r.randomGuessProbability * 100).toFixed(2)}%`, 'M / N, one random timetable'] as [string, string, string]] : []),
    ...(r.cxCount != null ? [['Compiled circuit', `${fmt(r.cxCount)} CX`, `depth ≈ ${fmt(r.circuitDepth ?? 0)}`] as [string, string, string]] : []),
  ]
  const nz = r.noise
  const pct = (v: number | null | undefined, d = 1) => (v == null ? '—' : `${(v * 100).toFixed(d)}%`)
  return (
    <Card>
      <CardHeader title="D · Simulation results" subtitle={`${r.simulator} · ${new Date(run.finishedAt).toLocaleTimeString('en-GB')}`}
        action={<Badge tone="actual">Qiskit Aer · backend</Badge>} />
      <div className="space-y-6 p-5">
        {stale && <p className="rounded-lg border border-[#F6DFB2] bg-[#FFF9EC] px-3 py-2 text-sm text-[#7A5210]">The configuration changed after this simulation. Run again to refresh.</p>}
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4 xl:grid-cols-7">
          {tiles.map(([k, v, h]) => <div key={k}><p className="text-xs text-muted">{k}</p><p className="text-xl font-semibold tracking-tight">{v}</p>{h && <p className="text-[11px] text-muted">{h}</p>}</div>)}
        </div>

        {nz && (
          <div className="rounded-lg border border-line bg-surface p-4">
            <h3 className="text-sm font-semibold">Noise score</h3>
            <p className="mt-0.5 text-[11px] text-muted">CX error {nz.cxError.toExponential(0)} · single-qubit error {(nz.cxError / 10).toExponential(0)} · readout error {pct(nz.readoutError)}</p>
            <div className="mt-3 grid grid-cols-2 gap-4 md:grid-cols-5">
              <div><p className="text-xs text-muted">Ideal success</p><p className="text-xl font-semibold tracking-tight">{pct(nz.idealSuccess)}</p><p className="text-[11px] text-muted">Same circuit, no noise</p></div>
              <div><p className="text-xs text-muted">Noisy success</p><p className="text-xl font-semibold tracking-tight">{pct(nz.noisySuccess)}</p><p className="text-[11px] text-muted">Valid shots / all shots</p></div>
              <div><p className="text-xs text-muted">After readout mitigation</p><p className="text-xl font-semibold tracking-tight">{pct(nz.mitigatedSuccess)}</p><p className="text-[11px] text-muted">{nz.mitigatedSuccess == null ? 'No readout error to undo' : 'Confusion matrix inverted'}</p></div>
              <div><p className="text-xs text-muted">Advantage retention</p><p className={cn('text-xl font-semibold tracking-tight', (nz.advantageRetention ?? 0) < 0.1 && 'text-[#9B3030]')}>{nz.advantageRetention == null ? '—' : nz.advantageRetention.toFixed(2)}</p><p className="text-[11px] text-muted">1 = unaffected · 0 = random guessing</p></div>
              <div><p className="text-xs text-muted">Hellinger fidelity</p><p className="text-xl font-semibold tracking-tight">{nz.hellingerFidelity.toFixed(2)}</p><p className="text-[11px] text-muted">Noisy vs ideal histogram</p></div>
            </div>
          </div>
        )}

        <div>
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold">Measurement histogram</h3>
            <div className="ml-auto flex gap-2 text-xs">
              <select aria-label="Metric" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)} className="rounded-lg border border-line bg-white px-2 py-1.5"><option value="count">Counts</option><option value="probability">Probability</option></select>
              <select aria-label="Top states" value={top} onChange={(e) => setTop(Number(e.target.value))} className="rounded-lg border border-line bg-white px-2 py-1.5">{[8, 16, 32].map((n) => <option key={n} value={n}>Top {n}</option>)}</select>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={data} margin={{ top: 8, right: 8, left: -8, bottom: 40 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF2" vertical={false} />
              <XAxis dataKey="bits" tick={{ ...axis, fontFamily: 'ui-monospace, monospace' }} angle={-60} textAnchor="end" interval={0} axisLine={false} tickLine={false} />
              <YAxis tick={axis} axisLine={false} tickLine={false} tickFormatter={(v) => (mode === 'probability' ? `${(v * 100).toFixed(0)}%` : v)} />
              <Tooltip cursor={{ fill: '#F7F9FC' }} contentStyle={tip} formatter={(_v, _n, p) => [`${p.payload.count} shots · ${(p.payload.probability * 100).toFixed(2)}%`, p.payload.valid ? 'Valid schedule' : 'Invalid']} labelFormatter={(l) => `|${l}⟩`} />
              <Bar dataKey="value" radius={[4, 4, 0, 0]} cursor="pointer" onClick={(d: any) => onSelect(d.bits)}>
                {data.map((d) => <Cell key={d.bits} fill={d.valid ? '#16A36A' : '#B8C2D4'} stroke={d.bits === bits ? '#172033' : 'none'} strokeWidth={2} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <p className="mt-1 flex flex-wrap items-center gap-4 text-xs text-muted">
            <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-success" />Valid</span>
            <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-sm bg-[#B8C2D4]" />Invalid</span>
            <span>Click a bar to decode it. Showing {data.length} of {ms.length} measured states.</span>
          </p>
        </div>

        <div className="grid gap-6 xl:grid-cols-2">
          <div>
            <h3 className="mb-2 text-sm font-semibold">Most frequent states</h3>
            <div className="max-h-72 overflow-auto rounded-lg border border-line">
              <table className="w-full text-left text-sm">
                <thead className="sticky top-0 bg-surface text-xs text-muted"><tr>{['#', 'Bitstring', 'Count', 'Prob.', 'Result'].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
                <tbody>
                  {ms.slice(0, 20).map((m, i) => (
                    <tr key={m.bitstring} onClick={() => onSelect(m.bitstring)} className={cn('cursor-pointer border-t border-line hover:bg-surface', m.bitstring === bits && 'bg-primary-soft')}>
                      <td className="px-3 py-2 text-muted">{i + 1}</td>
                      <td className="px-3 py-2 font-mono text-xs">{m.bitstring}</td>
                      <td className="px-3 py-2">{m.count}</td>
                      <td className="px-3 py-2">{(m.probability * 100).toFixed(2)}%</td>
                      <td className="px-3 py-2"><Badge tone={m.valid ? 'actual' : 'neutral'}>{m.valid ? 'Valid' : 'Invalid'}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div>
            <h3 className="mb-2 text-sm font-semibold">Success probability vs iterations <span className="font-normal text-muted">(theoretical)</span></h3>
            {curve.length === 0 ? <p className="rounded-lg bg-surface p-4 text-sm text-muted">The oracle marks no states for this configuration, so amplification has nothing to find.</p> : (
              <ResponsiveContainer width="100%" height={240}>
                <LineChart data={curve} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5EAF2" />
                  <XAxis dataKey="k" tick={axis} axisLine={false} tickLine={false} label={{ value: 'Iterations', position: 'insideBottom', offset: -2, fontSize: 11, fill: '#64748B' }} height={36} />
                  <YAxis tick={axis} domain={[0, 1]} tickFormatter={(v) => `${v * 100}%`} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={tip} formatter={(v) => [`${(Number(v) * 100).toFixed(1)}%`, 'Success']} labelFormatter={(k) => `${k} iterations`} />
                  <Line dataKey="p" stroke="#8065E8" strokeWidth={2} dot={false} />
                  <ReferenceDot x={r.iterations} y={theoreticalSuccess(M, N, r.iterations ?? 0)} r={5} fill="#8065E8" stroke="#fff" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div>
          <h3 className="mb-2 text-sm font-semibold">Decoded assignment <span className="font-mono text-xs font-normal text-quantum">|{bits}⟩</span></h3>
          {!slotIds ? <p className="rounded-lg bg-surface p-4 text-sm text-danger">This state maps a course to a non-existent time slot, so it is invalid.</p> : validationError ? <p className="rounded-lg border border-[#F2C4C4] bg-[#FDF3F3] p-4 text-sm text-[#9B3030]">{validationError}</p> : !tt ? <p className="rounded-lg bg-surface p-4 text-sm text-muted">{checking ? 'Validating this state with the backend…' : 'No verdict yet.'}</p> : (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <Badge tone={tt.valid ? 'actual' : 'demo'}>{tt.valid ? 'Valid schedule' : 'Invalid schedule'}</Badge>
                {ms.find((m) => m.bitstring === bits) ? <span className="text-muted">Measured {ms.find((m) => m.bitstring === bits)!.count} times</span> : <span className="text-muted">Not measured in this run</span>}
              </div>
              {!tt.valid && <ul className="text-xs text-danger">{tt.conflicts.map((c) => <li key={c}>{c}</li>)}</ul>}
              <TimetableGrid config={config} timetable={tt} />
            </div>
          )}
        </div>
      </div>
    </Card>
  )
}
