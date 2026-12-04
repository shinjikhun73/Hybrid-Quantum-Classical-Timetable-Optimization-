import axios from 'axios'
import { api } from './api'
import { qubitsNeeded } from '@/lib/scheduling'
import type { AlgorithmResult, Experiment, ProblemConfiguration, Timetable } from '@/types'

export async function validateSchedule(cfg: ProblemConfiguration, assignments: Timetable['assignments']) {
  return (await api.post<Timetable>('/api/scheduling/validate', { configuration: cfg, assignments })).data
}
export const runBruteForce = async (cfg: ProblemConfiguration) =>
  (await api.post<{ result: AlgorithmResult }>('/api/scheduling/brute-force', { configuration: cfg })).data.result
export const runBacktracking = async (cfg: ProblemConfiguration) =>
  (await api.post<{ result: AlgorithmResult }>('/api/scheduling/backtracking', { configuration: cfg })).data.result
export const compareAlgorithms = async (cfg: ProblemConfiguration) =>
  (await api.post<Experiment>('/api/scheduling/compare', { configuration: cfg })).data

export async function getExperiments(): Promise<Experiment[]> {
  return (await api.get<Experiment[]>('/api/experiments')).data
}
export async function getExperiment(id: string): Promise<Experiment | undefined> {
  return (await api.get<Experiment>(`/api/experiments/${id}`)).data
}

import type { AlgorithmKey, AlgorithmRunResponse, GasRunResponse, GeneratorRun, QaoaRunResponse } from '@/types'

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
const ENDPOINT: Record<AlgorithmKey, string> = {
  'brute-force': '/api/scheduling/brute-force',
  backtracking: '/api/scheduling/backtracking',
  'branch-and-bound': '/api/scheduling/branch-and-bound',
  grover: '/api/scheduling/grover',
  gas: '/api/scheduling/gas',
  qaoa: '/api/scheduling/qaoa',
}
const LONG_RUNNING_SOLVER_TIMEOUT_MS = 5 * 60 * 1000
/** Keep the long-running GAS simulator off live demos at the maximum supported size. */
export function runBlocker(algorithm: AlgorithmKey, cfg: ProblemConfiguration) {
  if (algorithm === 'gas' && qubitsNeeded(cfg) >= 16) {
    return 'GAS is too slow for a live demo at 16 or more data qubits. Try unitime-small or unitime-loose, or see the saved results.'
  }
  return null
}

/** Run one algorithm through the FastAPI backend. */
export async function generate(algorithm: AlgorithmKey, cfg: ProblemConfiguration, opts: GenerateOptions): Promise<GeneratorRun> {
  const configSig = JSON.stringify(cfg)
  const finishedAt = () => new Date().toISOString()
  const algorithmOptions = algorithm === 'grover'
    ? { iterations: opts.iterations ?? undefined, shots: opts.shots, simulator: opts.simulator, cxError: opts.cxError, readoutError: opts.readoutError }
    : algorithm === 'gas'
      ? { roundsWithoutImprovement: opts.roundsWithoutImprovement, seed: opts.seed }
      : algorithm === 'qaoa'
        ? { layers: opts.layers, seed: opts.seed }
        : {}
  const body = { configuration: cfg, ...algorithmOptions }
  const requestConfig = algorithm === 'gas' || algorithm === 'qaoa'
    ? { timeout: LONG_RUNNING_SOLVER_TIMEOUT_MS }
    : undefined
  const response = algorithm === 'gas'
    ? await api.post<GasRunResponse>(ENDPOINT[algorithm], body, requestConfig)
    : algorithm === 'qaoa'
      ? await api.post<QaoaRunResponse>(ENDPOINT[algorithm], body, requestConfig)
      : await api.post<AlgorithmRunResponse>(ENDPOINT[algorithm], body, requestConfig)
  const { data } = response
  const timetables = data.timetables.filter((t) => t.valid)
  return { algorithm, result: data.result, timetables, totalValid: data.result.validSchedules, source: 'backend', configSig, finishedAt: finishedAt(), notes: [] }
}

/** True when the backend answered 501: the algorithm exists in the UI but not yet on the server. */
export const isNotImplemented = (e: unknown) => axios.isAxiosError(e) && e.response?.status === 501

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
  for (const k of keys) {
    try { runs.push(await generate(k, cfg, opts)) }
    catch (e) { if (isNotImplemented(e)) skipped.push(k); else throw e }
  }
  if (runs.length === 0) throw new Error('No requested algorithm is available on the backend yet.')
  return { runs, skipped }
}
