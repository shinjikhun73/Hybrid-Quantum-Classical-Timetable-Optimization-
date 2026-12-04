import { bitsPerCourse, qubitsNeeded } from './problemSize'
import type { ProblemConfiguration } from '@/types'

// Display-only mirror of backend/app/engine/encoder.py: a course's bits hold the INDEX of its
// slot in configuration.timeSlots, course 1 leftmost. Decoding a bitstring says which slots a
// measurement picked; whether that pick is a valid timetable is always answered by the API.

/** Decode a bitstring to one slot id per course; null when a course maps to a non-existent slot. */
export function decodeBitstring(cfg: ProblemConfiguration, bits: string): string[] | null {
  const width = bitsPerCourse(cfg)
  const slotIds: string[] = []
  for (let i = 0; i < cfg.courses.length; i++) {
    const slot = cfg.timeSlots[parseInt(bits.slice(i * width, (i + 1) * width), 2)]
    if (!slot) return null
    slotIds.push(slot.id)
  }
  return slotIds
}

/** Basis state number to its bitstring, padded to the problem's qubit count. */
export const stateToBits = (cfg: ProblemConfiguration, state: number) =>
  state.toString(2).padStart(qubitsNeeded(cfg), '0')
