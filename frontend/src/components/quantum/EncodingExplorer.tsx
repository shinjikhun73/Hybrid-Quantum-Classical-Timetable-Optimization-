import { CheckCircle2, XCircle } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { decodeBitstring } from '@/lib/encoding'
import { bitsPerCourse } from '@/lib/problemSize'
import { useValidatedTimetable } from '@/hooks/useValidatedTimetable'
import { cn } from '@/lib/utils'
import type { ProblemConfiguration } from '@/types'

export default function EncodingExplorer({ config, bits, onBits }: { config: ProblemConfiguration; bits: string; onBits: (b: string) => void }) {
  const b = bitsPerCourse(config)
  const patterns = Array.from({ length: 2 ** b }, (_, i) => i.toString(2).padStart(b, '0'))
  // Decoding is a display convention; whether the decoded pick is valid is answered by the backend.
  const slotIds = decodeBitstring(config, bits)
  const { timetable: tt, checking, error: validationError } = useValidatedTimetable(config, slotIds, bits)
  const setCourse = (ci: number, pattern: string) => onBits(bits.slice(0, ci * b) + pattern + bits.slice((ci + 1) * b))
  const slotOf = (p: string) => config.timeSlots[parseInt(p, 2)]?.label

  return (
    <Card>
      <CardHeader title="B · Timetable encoding" subtitle={`${b} qubits encode one course's time slot. Select states to preview a decoded timetable; this is separate from GAS results.`} />
      <div className="space-y-5 p-5">
        <div className="flex flex-wrap gap-2">
          {patterns.map((p) => (
            <span key={p} className={cn('rounded-lg border px-3 py-1.5 font-mono text-sm', slotOf(p) ? 'border-[#DDD5FA] bg-[#F6F4FE]' : 'border-dashed border-line text-muted')}>
              <span className="font-semibold text-quantum">{p}</span> = {slotOf(p) ?? 'unused'}
            </span>
          ))}
        </div>

        {config.courses.length === 0 ? <p className="text-sm text-muted">Add courses in Problem Configuration to see the mapping.</p> : (
          <div className="overflow-x-auto rounded-lg border border-line">
            <table className="w-full min-w-[620px] text-left text-sm">
              <thead className="bg-surface text-xs text-muted"><tr>{['Course', 'Qubits', 'Binary state', 'Decoded time slot'].map((h) => <th key={h} className="px-4 py-2.5 font-medium">{h}</th>)}</tr></thead>
              <tbody>
                {config.courses.map((c, ci) => {
                  const cur = bits.slice(ci * b, (ci + 1) * b)
                  return (
                    <tr key={c.id} className="border-t border-line">
                      <td className="px-4 py-3"><span className="font-mono text-xs">{c.id}</span> <span className="font-medium">{c.name}</span></td>
                      <td className="px-4 py-3 font-mono text-xs text-muted">{Array.from({ length: b }, (_, j) => `q${ci * b + j}`).join(' ')}</td>
                      <td className="px-4 py-3">
                        <div role="radiogroup" aria-label={`State for ${c.id}`} className="inline-flex overflow-hidden rounded-lg border border-line">
                          {patterns.map((p) => (
                            <button key={p} role="radio" aria-checked={cur === p} onClick={() => setCourse(ci, p)}
                              className={cn('px-3 py-1.5 font-mono text-xs transition-colors', cur === p ? 'bg-quantum text-white' : 'bg-white text-muted hover:bg-surface')}>{p}</button>
                          ))}
                        </div>
                      </td>
                      <td className="px-4 py-3">{slotOf(cur) ?? <span className="text-danger">Non-existent slot</span>}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-4 rounded-lg bg-surface p-4">
          <div>
            <p className="text-xs text-muted">Full state (course 1 leftmost)</p>
            <p className="font-mono text-lg font-semibold tracking-wider text-quantum">
              |{Array.from({ length: config.courses.length }, (_, i) => bits.slice(i * b, (i + 1) * b)).join(' ')}⟩
            </p>
            <p className="text-xs text-muted">Basis state {parseInt(bits || '0', 2)} of {2 ** bits.length}</p>
          </div>
          <div className="ml-auto text-sm">
            {!slotIds ? <Badge tone="demo">Invalid · non-existent slot</Badge> : validationError ? <Badge tone="demo">{validationError}</Badge> : !tt ? <Badge tone="neutral">{checking ? 'Checking…' : 'No verdict yet'}</Badge> : tt.valid ? <span className="flex items-center gap-1.5 text-success"><CheckCircle2 className="size-4" />Valid schedule</span> : (
              <div><span className="flex items-center gap-1.5 text-danger"><XCircle className="size-4" />Invalid · {tt.conflicts.length} conflict{tt.conflicts.length > 1 ? 's' : ''}</span>
                <ul className="mt-1 text-xs text-muted">{tt.conflicts.slice(0, 3).map((c) => <li key={c}>{c}</li>)}</ul></div>
            )}
          </div>
        </div>
        <p className="text-xs text-muted">Bitstrings are displayed with course 1 leftmost. A backend using Qiskit may print counts in little-endian order, so reverse them when comparing.</p>
      </div>
    </Card>
  )
}
