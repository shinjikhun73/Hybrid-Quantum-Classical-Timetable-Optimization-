import type { ProblemConfiguration } from '@/types'
import { decodeBitstring, stateToBits } from './encoding'
import { qubitsNeeded, validate } from './scheduling'

/** Largest register the browser will enumerate to preview the oracle's marked set. */
export const MAX_PREVIEW_QUBITS = 16

export const groverBlocker = (cfg: ProblemConfiguration) => {
  const q = qubitsNeeded(cfg)
  if (q < 1) return 'Define courses and time slots first.'
  return q > MAX_PREVIEW_QUBITS ? `${q} qubits is too large to preview the oracle in the browser (limit ${MAX_PREVIEW_QUBITS}).` : null
}

/** Basis states whose decoded timetable satisfies every enabled constraint (the oracle's marked set). */
export function markedStates(cfg: ProblemConfiguration): number[] {
  const N = 2 ** qubitsNeeded(cfg)
  const out: number[] = []
  for (let s = 0; s < N; s++) {
    const slots = decodeBitstring(cfg, stateToBits(cfg, s))
    if (slots && validate(cfg, slots).valid) out.push(s)
  }
  return out
}
export const optimalIterations = (M: number, N: number) => (M > 0 && M < N ? Math.max(1, Math.floor((Math.PI / 4) * Math.sqrt(N / M))) : 0)
/** Theoretical probability of measuring a marked state after k Grover iterations. */
export const theoreticalSuccess = (M: number, N: number, k: number) => (M === 0 ? 0 : Math.sin((2 * k + 1) * Math.asin(Math.sqrt(M / N))) ** 2)
