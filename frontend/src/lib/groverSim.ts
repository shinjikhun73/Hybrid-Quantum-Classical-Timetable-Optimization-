import type { MeasurementResult, ProblemConfiguration, QuantumResult, Timetable } from '@/types'
import { decodeBitstring, stateToBits } from './encoding'
import { qubitsNeeded, validate } from './scheduling'
import { makeTimetable, STORE_CAP } from './solvers'

export const MAX_LOCAL_QUBITS = 16

export const groverBlocker = (cfg: ProblemConfiguration) => {
  const q = qubitsNeeded(cfg)
  if (q < 1) return 'Define courses and time slots first.'
  return q > MAX_LOCAL_QUBITS ? `${q} qubits exceeds the local simulation limit of ${MAX_LOCAL_QUBITS}.` : null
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

/**
 * Local analytic simulation of Grover's algorithm for a single-oracle search.
 * The oracle marks states that decode to a valid timetable; amplitudes after k
 * iterations follow sin^2((2k+1)θ) with θ = asin(sqrt(M/N)). This is NOT a Qiskit Aer run.
 */
export function simulateGrover(cfg: ProblemConfiguration, opts: { iterations?: number | null; shots: number }) {
  const t0 = performance.now()
  const q = qubitsNeeded(cfg)
  const N = 2 ** q
  const marked = markedStates(cfg)
  const isMarked = new Set(marked)
  const M = marked.length
  const optimal = optimalIterations(M, N)
  const k = opts.iterations ?? optimal
  const pMarked = theoreticalSuccess(M, N, k)

  const counts = new Map<number, number>()
  for (let i = 0; i < opts.shots; i++) {
    const hitMarked = M > 0 && Math.random() < pMarked
    let state: number
    if (hitMarked) state = marked[Math.floor(Math.random() * M)]
    else do { state = Math.floor(Math.random() * N) } while (isMarked.has(state) && M < N)
    counts.set(state, (counts.get(state) ?? 0) + 1)
  }
  const measurements: MeasurementResult[] = [...counts.entries()]
    .map(([s, count]) => ({ bitstring: stateToBits(cfg, s), count, probability: count / opts.shots, valid: isMarked.has(s) }))
    .sort((a, b) => b.count - a.count)
  const validShots = measurements.filter((m) => m.valid).reduce((a, m) => a + m.count, 0)

  const timetables: Timetable[] = measurements
    .filter((m) => m.valid)
    .slice(0, STORE_CAP)
    .map((m, i) => makeTimetable(cfg, decodeBitstring(cfg, m.bitstring)!, `GR-${i + 1}`, { count: m.count }))
    .filter((t) => t.valid) // never surface an invalid schedule as a solution

  const result: QuantumResult = {
    algorithm: 'grover',
    validSchedules: timetables.length,
    executionMs: performance.now() - t0,
    effort: k,
    effortUnit: 'oracle queries',
    iterations: k,
    successProbability: pMarked,
    qubits: q,
    shots: opts.shots,
    simulator: 'Local state-vector model (JavaScript)',
    measurements,
    markedStates: M,
    totalStates: N,
    optimalIterations: optimal,
    measuredSuccessRate: validShots / opts.shots,
  }
  return { result, timetables, totalValid: timetables.length }
}
