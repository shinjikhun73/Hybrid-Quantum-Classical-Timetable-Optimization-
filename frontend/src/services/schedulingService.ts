import axios from 'axios'
import { api } from './api'
import { isSimulatedAlgorithm } from '@/lib/algorithms'
import { MAX_DATA_QUBITS, qubitsNeeded } from '@/lib/problemSize'
import type {
  AlgorithmKey,
  AlgorithmRunResponse,
  Experiment,
  GasRunResponse,
  GeneratorRun,
  ProblemConfiguration,
  QaoaRunResponse,
  ScheduleAssignment,
  Timetable,
} from '@/types'

const ENDPOINT: Record<AlgorithmKey, string> = {
  'brute-force': '/api/scheduling/brute-force',
  backtracking: '/api/scheduling/backtracking',
  'branch-and-bound': '/api/scheduling/branch-and-bound',
  grover: '/api/scheduling/grover',
  gas: '/api/scheduling/gas',
  qaoa: '/api/scheduling/qaoa',
}
/** GAS and QAOA simulate real circuits, so they need far more than the client's default 15 s. */
const LONG_RUNNING_SOLVER_TIMEOUT_MS = 5 * 60 * 1000

export interface GenerateOptions {
  iterations?: number | null
  shots: number
  simulator?: string
  cxError?: number
  readoutError?: number
  roundsWithoutImprovement?: number
  seed?: number
  layers?: number
}

/** Validate one timetable. Every constraint rule lives in the backend validator. */
export async function validateSchedule(cfg: ProblemConfiguration, assignments: ScheduleAssignment[]) {
  return (await api.post<Timetable>('/api/scheduling/validate', { configuration: cfg, assignments })).data
}

/** Brute force enumerates the whole search space, so its result also tells us how many timetables are valid. */
export const runBruteForce = async (cfg: ProblemConfiguration) =>
  (await api.post<AlgorithmRunResponse>(ENDPOINT['brute-force'], { configuration: cfg })).data.result

export async function getExperiments(): Promise<Experiment[]> {
  return (await api.get<Experiment[]>('/api/experiments')).data
}

/** Only the options the chosen solver understands; the backend ignores nothing silently. */
function optionsFor(algorithm: AlgorithmKey, opts: GenerateOptions) {
  if (algorithm === 'grover') {
    return { iterations: opts.iterations ?? undefined, shots: opts.shots, simulator: opts.simulator, cxError: opts.cxError, readoutError: opts.readoutError }
  }
  if (algorithm === 'gas') return { roundsWithoutImprovement: opts.roundsWithoutImprovement, seed: opts.seed }
  if (algorithm === 'qaoa') return { layers: opts.layers, seed: opts.seed }
  return {}
}

/** Reasons the UI refuses to start a run, so the user is not left waiting for an HTTP 422. */
export function runBlocker(algorithm: AlgorithmKey, cfg: ProblemConfiguration): string | null {
  if (cfg.courses.length === 0 || cfg.timeSlots.length === 0) return 'Define courses and time slots first.'
  if (!isSimulatedAlgorithm(algorithm)) return null
  const qubits = qubitsNeeded(cfg)
  if (qubits > MAX_DATA_QUBITS) {
    return `This problem needs ${qubits} data qubits; the quantum endpoints accept at most ${MAX_DATA_QUBITS}. Use a smaller dataset.`
  }
  // GAS at the largest supported size takes 12 to 72 minutes on the simulator: too slow for a live demo.
  if (algorithm === 'gas' && qubits >= MAX_DATA_QUBITS) {
    return `GAS is too slow for a live demo at ${MAX_DATA_QUBITS} data qubits. Try unitime-small or unitime-loose, or see the saved results.`
  }
  return null
}

/** Run one algorithm through the FastAPI backend. */
export async function generate(algorithm: AlgorithmKey, cfg: ProblemConfiguration, opts: GenerateOptions): Promise<GeneratorRun> {
  const body = { configuration: cfg, ...optionsFor(algorithm, opts) }
  const slow = algorithm === 'gas' || algorithm === 'qaoa'
  // GasRunResponse and QaoaRunResponse only widen `result`, so one request type covers all solvers.
  const { data } = await api.post<AlgorithmRunResponse | GasRunResponse | QaoaRunResponse>(
    ENDPOINT[algorithm],
    body,
    slow ? { timeout: LONG_RUNNING_SOLVER_TIMEOUT_MS } : undefined,
  )
  return {
    algorithm,
    result: data.result,
    timetables: data.timetables.filter((t) => t.valid),
    totalValid: data.result.validSchedules,
    source: 'backend',
    configSig: JSON.stringify(cfg),
    finishedAt: new Date().toISOString(),
    notes: [],
  }
}

/** True when the backend answered 501: the algorithm exists in the UI but not yet on the server. */
const isNotImplemented = (e: unknown) => axios.isAxiosError(e) && e.response?.status === 501

/** A user-facing message from a failed API call, preferring the backend's own `detail`. */
export function apiErrorMessage(e: unknown, fallback: string) {
  if (!axios.isAxiosError(e)) return fallback
  if (!e.response) {
    if (e.code === 'ECONNABORTED' || e.code === 'ETIMEDOUT') {
      return 'The solver request timed out. Try a smaller dataset or fewer quantum settings.'
    }
    return 'Backend is unreachable. Start the FastAPI server on port 8000.'
  }
  const detail = (e.response.data as { detail?: unknown } | undefined)?.detail
  return typeof detail === 'string' ? detail : fallback
}

/** Run several algorithms in order; ones the backend has not implemented yet (501) are skipped. */
export async function generateAvailable(keys: AlgorithmKey[], cfg: ProblemConfiguration, opts: GenerateOptions) {
  const runs: GeneratorRun[] = []
  const skipped: AlgorithmKey[] = []
  for (const key of keys) {
    try {
      runs.push(await generate(key, cfg, opts))
    } catch (e) {
      if (!isNotImplemented(e)) throw e
      skipped.push(key)
    }
  }
  if (runs.length === 0) throw new Error('No requested algorithm is available on the backend yet.')
  return { runs, skipped }
}
