import { Atom, Loader2, Play, RotateCcw } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import { Badge } from '@/components/shared/Badge'
import { fmt } from '@/lib/utils'

interface Props {
  dataQubits: number
  searchSpace: number
  costQubits: number | null
  roundsWithoutImprovement: number
  onRoundsWithoutImprovement: (rounds: number) => void
  seed: number | null
  onSeed: (seed: number | null) => void
  running: boolean
  hasResult: boolean
  blocker: string | null
  onRun: () => void
  onReset: () => void
}

const input = 'mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-quantum focus:ring-2 focus:ring-quantum/20'

export default function GasConfigCard(p: Props) {
  return (
    <Card>
      <CardHeader title="A · GAS configuration" subtitle="Grover Adaptive Search uses a cost threshold and adapts its search between circuit rounds." action={<Badge tone="actual">Backend mode</Badge>} />
      <div className="grid gap-4 p-5 sm:grid-cols-2 xl:grid-cols-4">
        <div>
          <p className="text-xs font-medium">Data qubits</p>
          <p className="mt-1 rounded-lg bg-surface px-3 py-2 text-sm font-semibold">{p.dataQubits}</p>
          <p className="mt-1 text-[11px] text-muted">Encode course time-slot assignments</p>
        </div>
        <div>
          <p className="text-xs font-medium">Cost register</p>
          <p className="mt-1 rounded-lg bg-surface px-3 py-2 text-sm font-semibold">{p.costQubits == null ? 'Computed on run' : `${p.costQubits} qubits`}</p>
          <p className="mt-1 text-[11px] text-muted">Ancilla register for the threshold oracle</p>
        </div>
        <div>
          <p className="text-xs font-medium">Search states</p>
          <p className="mt-1 rounded-lg bg-surface px-3 py-2 text-sm font-semibold">{fmt(p.searchSpace)}</p>
          <p className="mt-1 text-[11px] text-muted">2^{p.dataQubits} encoded states; some may be unused</p>
        </div>
        <label className="text-xs font-medium">Stop after non-improving rounds
          <input type="number" min={1} max={100} value={p.roundsWithoutImprovement}
            onChange={(e) => p.onRoundsWithoutImprovement(Math.max(1, Math.min(100, Math.floor(Number(e.target.value) || 1))))}
            className={input} />
          <span className="mt-1 block text-[11px] font-normal text-muted">Applied after a valid schedule has been found (1–100).</span>
        </label>
        <label className="text-xs font-medium sm:col-span-2 xl:col-span-4">Random seed <span className="font-normal text-muted">(optional)</span>
          <input type="number" step={1} placeholder="Random on each run" value={p.seed ?? ''}
            onChange={(e) => {
              const value = e.target.value
              if (!value) p.onSeed(null)
              else if (Number.isFinite(Number(value))) p.onSeed(Math.floor(Number(value)))
            }}
            className={input} />
          <span className="mt-1 block text-[11px] font-normal text-muted">Use the same seed to reproduce a run. Each GAS circuit round uses one measurement.</span>
        </label>
      </div>
      {p.blocker && <p className="mx-5 mb-4 rounded-lg border border-[#F2C4C4] bg-[#FDF3F3] px-3 py-2 text-sm text-[#9B3030]">{p.blocker}</p>}
      <div className="flex flex-wrap items-center gap-2 border-t border-line px-5 py-4">
        <span className="mr-2 text-xs font-semibold uppercase tracking-wide text-muted">Controls</span>
        <Button variant="primary" className="bg-quantum hover:bg-[#6c52d0]" disabled={p.running || !!p.blocker} onClick={p.onRun}>
          {p.running ? <Loader2 className="size-4 animate-spin" /> : <Atom className="size-4" />}{p.running ? 'Running GAS…' : 'Run GAS solver'}
        </Button>
        <Button disabled={p.running || !p.hasResult} onClick={p.onReset}><RotateCcw className="size-4" />Reset run</Button>
      </div>
    </Card>
  )
}
