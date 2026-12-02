import axios from 'axios'
import { api } from './api'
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

import type { AlgorithmKey, GeneratorRun } from '@/types'

export interface GenerateOptions { iterations?: number | null; shots: number; simulator?: string; cxError?: number; readoutError?: number }
const ENDPOINT: Record<AlgorithmKey, string> = {
  'brute-force': '/api/scheduling/brute-force',
  backtracking: '/api/scheduling/backtracking',
  grover: '/api/scheduling/grover',
}
/** The server validates the configuration and reports any execution limits. */
export function runBlocker(algorithm: AlgorithmKey, cfg: ProblemConfiguration) {
  void algorithm
  void cfg
  return null
}

/** Run one algorithm through the FastAPI backend. */
export async function generate(algorithm: AlgorithmKey, cfg: ProblemConfiguration, opts: GenerateOptions): Promise<GeneratorRun> {
  const configSig = JSON.stringify(cfg)
  const finishedAt = () => new Date().toISOString()
  const { data } = await api.post<{ result: AlgorithmResult; timetables: Timetable[] }>(ENDPOINT[algorithm], { configuration: cfg, iterations: opts.iterations ?? undefined, shots: opts.shots, simulator: opts.simulator, cxError: opts.cxError, readoutError: opts.readoutError })
  const timetables = data.timetables.filter((t) => t.valid)
  return { algorithm, result: data.result, timetables, totalValid: data.result.validSchedules, source: 'backend', configSig, finishedAt: finishedAt(), notes: [] }
}

/** True when the backend answered 501: the algorithm exists in the UI but not yet on the server. */
export const isNotImplemented = (e: unknown) => axios.isAxiosError(e) && e.response?.status === 501

/** A user-facing message from a failed API call, preferring the backend's own `detail`. */
export function apiErrorMessage(e: unknown, fallback: string) {
  if (!axios.isAxiosError(e)) return fallback
  if (!e.response) return 'Backend is unreachable. Start the FastAPI server on port 8000.'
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
