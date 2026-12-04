import { Atom, GitBranch, Layers, ListTree, Search } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { AlgorithmChoice } from '@/stores/generatorStore'

const OPTIONS: { key: AlgorithmChoice; label: string; icon: typeof Atom; text: string; unit: string }[] = [
  { key: 'brute-force', label: 'Brute Force', icon: ListTree, text: 'Evaluates every candidate schedule in the search space.', unit: 'Counts candidate evaluations' },
  { key: 'backtracking', label: 'Backtracking', icon: GitBranch, text: 'Assigns courses one by one and prunes conflicting partial schedules.', unit: 'Counts search nodes' },
  { key: 'branch-and-bound', label: 'Branch and Bound', icon: Search, text: 'Finds the exact minimum-cost timetable while pruning non-promising branches.', unit: 'Counts search nodes · exact optimum' },
  { key: 'grover', label: "Grover's Algorithm", icon: Atom, text: 'Amplitude amplification over the encoded search space, then measurement.', unit: 'Counts oracle queries' },
  { key: 'gas', label: 'Grover Adaptive Search', icon: Atom, text: 'Iteratively searches for lower-cost timetables with a threshold oracle.', unit: 'Simulated · counts oracle queries' },
  { key: 'qaoa', label: 'QAOA', icon: Atom, text: 'Samples low-cost solutions with a layered variational quantum circuit.', unit: 'Simulated · counts circuit runs' },
  { key: 'all', label: 'Compare All', icon: Layers, text: 'Runs the available solvers on the same configuration.', unit: 'Units are reported separately' },
]

export default function AlgorithmSelector({ value, onChange, disabled }: { value: AlgorithmChoice; onChange: (a: AlgorithmChoice) => void; disabled?: boolean }) {
  return (
    <div role="radiogroup" aria-label="Algorithm" className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      {OPTIONS.map(({ key, label, icon: Icon, text, unit }) => {
        const on = value === key
        const quantum = key === 'grover' || key === 'gas' || key === 'qaoa'
        return (
          <button key={key} role="radio" aria-checked={on} disabled={disabled} onClick={() => onChange(key)}
            className={cn('rounded-xl border p-4 text-left transition-all disabled:opacity-60', on ? (quantum ? 'border-quantum bg-[#F6F4FE] ring-1 ring-quantum' : 'border-primary bg-primary-soft ring-1 ring-primary') : 'border-line bg-white hover:border-[#C9D3E6] hover:shadow-sm')}>
            <div className="mb-2 flex items-center gap-2">
              <span className={cn('grid size-8 place-items-center rounded-lg', quantum ? 'bg-[#E9E4FB] text-quantum' : 'bg-primary-soft text-primary')}><Icon className="size-4" /></span>
              <span className="text-sm font-semibold">{label}</span>
            </div>
            <p className="text-xs text-muted">{text}</p>
            <p className="mt-2 text-[11px] font-medium text-ink/70">{unit}</p>
          </button>
        )
      })}
    </div>
  )
}
