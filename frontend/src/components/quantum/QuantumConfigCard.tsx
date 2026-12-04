import { Loader2, Play, RotateCcw } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import { Badge } from '@/components/shared/Badge'
import { cxErrorOptions, readoutErrorOptions, simulators } from '@/lib/simulators'
import { fmt } from '@/lib/utils'

interface Props {
  qubits: number; space: number; marked: number | null; optimal: number | null
  iterations: number | null; onIterations: (n: number | null) => void
  shots: number; onShots: (n: number) => void
  simulator: string; onSimulator: (s: string) => void
  noisy: boolean
  cxError: number; onCxError: (p: number) => void
  readoutError: number; onReadoutError: (p: number) => void
  running: boolean; hasResult: boolean; blocker: string | null
  onRun: () => void; onReset: () => void
}
const input = 'mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-quantum focus:ring-2 focus:ring-quantum/20'

export default function QuantumConfigCard(p: Props) {
  return (
    <Card>
      <CardHeader title="A · Quantum configuration" subtitle="Qubits and search space follow the shared problem configuration." action={<Badge tone="actual">Backend mode</Badge>} />
      <div className="grid gap-4 p-5 sm:grid-cols-2 xl:grid-cols-5">
        <div><p className="text-xs font-medium">Number of qubits</p><p className="mt-1 rounded-lg bg-surface px-3 py-2 text-sm font-semibold">{p.qubits}</p><p className="mt-1 text-[11px] text-muted">Derived from courses × slots</p></div>
        <div><p className="text-xs font-medium">Search space</p><p className="mt-1 rounded-lg bg-surface px-3 py-2 text-sm font-semibold">{fmt(2 ** p.qubits)} states</p><p className="mt-1 text-[11px] text-muted">2^{p.qubits}</p></div>
        <label className="text-xs font-medium">Grover iterations
          <input type="number" min={0} max={64} placeholder={p.optimal !== null ? `Auto (${p.optimal})` : 'Auto'} value={p.iterations ?? ''} onChange={(e) => p.onIterations(e.target.value === '' ? null : Math.max(0, Math.min(64, Math.floor(Number(e.target.value)))))} className={input} />
          <span className="mt-1 flex items-center justify-between text-[11px] font-normal text-muted">
            {p.optimal !== null ? `Optimal ≈ ${p.optimal} (M = ${p.marked}, last run)` : 'Auto: the backend picks the optimal count'}
            {p.optimal !== null && <button type="button" className="text-quantum hover:underline" onClick={() => p.onIterations(null)}>Use auto</button>}
          </span>
        </label>
        <label className="text-xs font-medium">Measurement shots
          <select value={p.shots} onChange={(e) => p.onShots(Number(e.target.value))} className={input}>{[256, 512, 1024, 2048, 4096, 8192].map((n) => <option key={n}>{n}</option>)}</select>
        </label>
        <label className="text-xs font-medium">Simulator
          <select value={p.simulator} onChange={(e) => p.onSimulator(e.target.value)} className={input}>
            {simulators.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </label>
      </div>
      {p.noisy && (
        <div className="mx-5 mb-4 grid gap-4 rounded-lg border border-line bg-surface p-4 sm:grid-cols-3">
          <label className="text-xs font-medium">Two-qubit (CX) gate error
            <select value={p.cxError} onChange={(e) => p.onCxError(Number(e.target.value))} className={input}>
              {cxErrorOptions.map((v) => <option key={v} value={v}>{v.toExponential(0)}{v === 1e-3 ? ' (today’s hardware)' : ''}</option>)}
            </select>
            <span className="mt-1 block text-[11px] font-normal text-muted">Single-qubit gates get one tenth of this</span>
          </label>
          <label className="text-xs font-medium">Readout error
            <select value={p.readoutError} onChange={(e) => p.onReadoutError(Number(e.target.value))} className={input}>
              {readoutErrorOptions.map((v) => <option key={v} value={v}>{(v * 100).toFixed(1)}%</option>)}
            </select>
            <span className="mt-1 block text-[11px] font-normal text-muted">Chance each measured bit flips</span>
          </label>
          <p className="self-center text-[11px] text-muted">Exact density-matrix simulation of depolarizing gate noise and readout noise. Results include readout mitigation and noise scores.</p>
        </div>
      )}
      {p.blocker && <p className="mx-5 mb-4 rounded-lg border border-[#F2C4C4] bg-[#FDF3F3] px-3 py-2 text-sm text-[#9B3030]">{p.blocker}</p>}
      <div className="flex flex-wrap items-center gap-2 border-t border-line px-5 py-4">
        <span className="mr-2 text-xs font-semibold uppercase tracking-wide text-muted">Controls</span>
        <Button variant="primary" className="bg-quantum hover:bg-[#6c52d0]" disabled={p.running || !!p.blocker} onClick={p.onRun}>
          {p.running ? <Loader2 className="size-4 animate-spin" /> : <Play className="size-4" />}{p.running ? 'Simulating…' : 'Run quantum simulation'}
        </Button>
        <Button disabled={p.running || !p.hasResult} onClick={p.onReset}><RotateCcw className="size-4" />Reset simulation</Button>
      </div>
    </Card>
  )
}
