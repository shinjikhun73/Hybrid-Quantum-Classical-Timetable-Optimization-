import type { ProblemConfiguration } from '@/types'
import { qubitsNeeded } from './scheduling'

export const bitsPerCourse = (cfg: ProblemConfiguration) => Math.ceil(Math.log2(Math.max(2, cfg.timeSlots.length)))

/** Bitstring of a schedule: course 1 first, two qubits per course for four slots (00 = Slot 1 ...). */
export function encodeSlots(cfg: ProblemConfiguration, slotIds: string[]) {
  const b = bitsPerCourse(cfg)
  return slotIds.map((s) => Math.max(0, cfg.timeSlots.findIndex((t) => t.id === s)).toString(2).padStart(b, '0')).join('')
}
/** Decode a bitstring to slot ids; null when a course maps to a non-existent slot. */
export function decodeBitstring(cfg: ProblemConfiguration, bits: string): string[] | null {
  const b = bitsPerCourse(cfg)
  const out: string[] = []
  for (let i = 0; i < cfg.courses.length; i++) {
    const slot = cfg.timeSlots[parseInt(bits.slice(i * b, (i + 1) * b), 2)]
    if (!slot) return null
    out.push(slot.id)
  }
  return out
}
export const stateToBits = (cfg: ProblemConfiguration, state: number) => state.toString(2).padStart(qubitsNeeded(cfg), '0')
