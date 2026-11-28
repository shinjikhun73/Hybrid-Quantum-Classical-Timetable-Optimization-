import { useState } from 'react'
import { Boxes } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import Modal from '@/components/shared/Modal'
import CircuitDiagram, { type CircuitStep } from './CircuitDiagram'
import { cn } from '@/lib/utils'
import type { ProblemConfiguration } from '@/types'

const STEPS: { key: CircuitStep; title: string; text: string }[] = [
  { key: 'h', title: '1 · Superposition', text: 'Hadamard gates put every qubit into an equal superposition of all basis states.' },
  { key: 'oracle', title: '2 · Oracle', text: 'Marks valid schedules by flipping their phase. It encodes the enabled constraints.' },
  { key: 'diffusion', title: '3 · Diffusion', text: 'Inverts amplitudes about the mean, boosting the marked states.' },
  { key: 'repeat', title: '4 · Repetition', text: 'Oracle and diffusion repeat. About π/4·√(N/M) iterations is optimal; more can overshoot.' },
  { key: 'measure', title: '5 · Measurement', text: 'All qubits are measured. The resulting bitstring is decoded to a timetable and validated.' },
]

export default function CircuitCard({ config, qubits, iterations, circuitText }: { config: ProblemConfiguration; qubits: number; iterations: number; circuitText?: string }) {
  const [active, setActive] = useState<CircuitStep | null>(null)
  const [open, setOpen] = useState(false)
  const rows: [string, string][] = [
    ['Qubits', String(qubits)], ['Classical bits', String(qubits)], ['Hadamard gates (initial)', String(qubits)],
    ['Oracle blocks', String(iterations)], ['Diffusion blocks', String(iterations)], ['Measurements', String(qubits)],
  ]
  return (
    <Card>
      <CardHeader title="C · Grover circuit" subtitle="Hover or select a step to highlight it in the circuit." action={<Button onClick={() => setOpen(true)}><Boxes className="size-4" />Circuit details</Button>} />
      <div className="grid gap-2 border-b border-line p-4 md:grid-cols-5">
        {STEPS.map((s) => (
          <button key={s.key} onClick={() => setActive(active === s.key ? null : s.key)} onMouseEnter={() => setActive(s.key)} onMouseLeave={() => setActive(null)}
            className={cn('rounded-lg border p-3 text-left transition-colors', active === s.key ? 'border-quantum bg-[#F6F4FE]' : 'border-line hover:bg-surface')}>
            <p className="text-xs font-semibold">{s.title}</p>
            <p className="mt-1 text-[11px] leading-snug text-muted">{s.text}</p>
          </button>
        ))}
      </div>
      <div className="p-5">
        {qubits < 1 ? <p className="text-sm text-muted">Define courses and time slots to draw the circuit.</p> : <CircuitDiagram config={config} qubits={qubits} iterations={iterations} active={active} />}
        <p className="mt-3 text-xs text-muted">Schematic generated from the current configuration and iteration count. Oracle and diffusion are drawn as composite blocks; this is not an exported Qiskit circuit.</p>
      </div>
      {open && (
        <Modal title="Circuit details" onClose={() => setOpen(false)} footer={<Button onClick={() => setOpen(false)}>Close</Button>}>
          <dl className="space-y-2 text-sm">{rows.map(([k, v]) => <div key={k} className="flex justify-between border-b border-line pb-2"><dt className="text-muted">{k}</dt><dd className="font-semibold">{v}</dd></div>)}</dl>
          <p className="mt-3 text-xs text-muted">Counts describe the logical structure; oracle and diffusion are composite blocks whose decomposed gate depth is not computed here.</p>
          <p className="mt-4 text-xs font-semibold">Backend circuit</p>
          {circuitText ? <pre className="mt-1 max-h-64 overflow-auto rounded-lg bg-surface p-3 text-[11px]">{circuitText}</pre> : <p className="mt-1 text-xs text-muted">Not available. No backend circuit has been received.</p>}
        </Modal>
      )}
    </Card>
  )
}
