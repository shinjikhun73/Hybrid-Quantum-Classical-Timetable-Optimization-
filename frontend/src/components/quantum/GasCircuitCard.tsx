import { useState } from 'react'
import { Boxes } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import Modal from '@/components/shared/Modal'
import { Badge } from '@/components/shared/Badge'
import GasCircuitDiagram, { type GasCircuitStep } from './GasCircuitDiagram'
import { cn } from '@/lib/utils'
import type { GasRoundResult, ProblemConfiguration } from '@/types'

const STEPS: { key: GasCircuitStep; title: string; text: string }[] = [
  { key: 'initialize', title: '1 · Initialize', text: 'Hadamard gates prepare a uniform superposition over timetable assignments.' },
  { key: 'oracle', title: '2 · Threshold oracle', text: 'Compute cost into a work register and mark assignments with cost below the current threshold y.' },
  { key: 'diffusion', title: '3 · Amplify', text: 'The diffuser acts on the timetable data register to amplify assignments marked by the oracle.' },
  { key: 'measure', title: '4 · Measure', text: 'One timetable is sampled per circuit round; its cost is checked classically.' },
  { key: 'adaptive', title: '5 · Adapt', text: 'A lower cost updates y and resets the search; otherwise BBHT grows the random iteration range.' },
]

export default function GasCircuitCard({ config, dataQubits, costQubits, rounds, selectedRound, onSelectRound }: {
  config: ProblemConfiguration
  dataQubits: number
  costQubits: number | null
  rounds: GasRoundResult[]
  selectedRound?: GasRoundResult
  onSelectRound: (round: number) => void
}) {
  const [active, setActive] = useState<GasCircuitStep | null>(null)
  const [open, setOpen] = useState(false)
  const threshold = selectedRound?.threshold
  const rows: [string, string][] = [
    ['Data qubits', String(dataQubits)],
    ['Cost-register qubits', costQubits == null ? 'Determined by the backend cost model' : String(costQubits)],
    ['Circuit round', selectedRound ? String(selectedRound.round) : 'Preview'],
    ['Threshold y', threshold == null ? 'Adaptive' : String(threshold)],
    ['Grover iterations k', selectedRound ? String(selectedRound.iterations) : 'Selected adaptively each round'],
    ['Measurements', '1 per circuit round'],
  ]

  return (
    <Card>
      <CardHeader title="C · GAS circuit and adaptive loop" subtitle="Select a round to inspect its threshold and iteration count."
        action={
          <div className="flex items-center gap-2">
            {rounds.length > 0 && (
              <select aria-label="Circuit round" value={selectedRound?.round ?? rounds[rounds.length - 1].round}
                onChange={(e) => onSelectRound(Number(e.target.value))}
                className="rounded-lg border border-line bg-white px-2.5 py-2 text-xs">
                {rounds.map((round) => <option key={round.round} value={round.round}>Round {round.round} · k={round.iterations}</option>)}
              </select>
            )}
            <Button onClick={() => setOpen(true)}><Boxes className="size-4" />Circuit details</Button>
          </div>
        } />
      <div className="grid gap-2 border-b border-line p-4 md:grid-cols-5">
        {STEPS.map((step) => (
          <button key={step.key} onClick={() => setActive(active === step.key ? null : step.key)}
            onMouseEnter={() => setActive(step.key)} onMouseLeave={() => setActive(null)}
            className={cn('rounded-lg border p-3 text-left transition-colors', active === step.key ? 'border-quantum bg-[#F6F4FE]' : 'border-line hover:bg-surface')}>
            <p className="text-xs font-semibold">{step.title}</p>
            <p className="mt-1 text-[11px] leading-snug text-muted">{step.text}</p>
          </button>
        ))}
      </div>
      <div className="space-y-4 p-5">
        <GasCircuitDiagram config={config} dataQubits={dataQubits} costQubits={costQubits} round={selectedRound} active={active} />
        <div className={cn('rounded-lg border border-line bg-surface p-3 text-xs text-muted', active === 'adaptive' && 'border-quantum bg-[#F6F4FE]')}>
          <span className="font-semibold text-ink">Classical feedback between rounds:</span> a lower measured cost sets the new threshold and resets iteration growth; otherwise the BBHT search range grows. GAS stops after the configured number of non-improving rounds once a valid schedule is found.
          {selectedRound && <span className="ml-1">This round measured cost {selectedRound.cost} and {selectedRound.improved ? 'improved the threshold.' : 'did not improve the threshold.'}</span>}
        </div>
        <p className="text-xs text-muted">Logical GAS schematic: the threshold oracle uncomputes its cost register, and only timetable data qubits are measured. The backend does not return a decomposed GAS circuit.</p>
      </div>
      {open && (
        <Modal title="GAS circuit details" onClose={() => setOpen(false)} footer={<Button onClick={() => setOpen(false)}>Close</Button>}>
          <dl className="space-y-2 text-sm">{rows.map(([key, value]) => <div key={key} className="flex justify-between gap-4 border-b border-line pb-2"><dt className="text-muted">{key}</dt><dd className="text-right font-semibold">{value}</dd></div>)}</dl>
          {selectedRound && <p className="mt-3 text-xs text-muted">Measured bitstring: <span className="font-mono">{selectedRound.bitstring}</span> · cost {selectedRound.cost} · cumulative oracle calls {selectedRound.oracleCalls}</p>}
          <p className="mt-4 text-xs text-muted">The oracle marks timetable assignments whose encoded cost is below y. Circuit details are a logical schematic, not a transpiled gate listing.</p>
        </Modal>
      )}
    </Card>
  )
}
