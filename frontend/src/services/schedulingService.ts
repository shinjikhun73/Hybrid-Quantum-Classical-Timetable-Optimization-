import { api, USE_MOCK } from './api'
import { demoExperiments } from '@/data/mockData'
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
  if (USE_MOCK) return demoExperiments
  return (await api.get<Experiment[]>('/api/experiments')).data
}
export async function getExperiment(id: string): Promise<Experiment | undefined> {
  if (USE_MOCK) return demoExperiments.find((e) => e.id === id)
  return (await api.get<Experiment>(`/api/experiments/${id}`)).data
}

import { backtracking, bruteForce, bruteForceBlocker } from '@/lib/solvers'
import { groverBlocker, simulateGrover } from '@/lib/groverSim'
import type { AlgorithmKey, GeneratorRun } from '@/types'

export interface GenerateOptions { iterations?: number | null; shots: number; simulator?: string }
const ENDPOINT: Record<AlgorithmKey, string> = {
  'brute-force': '/api/scheduling/brute-force',
  backtracking: '/api/scheduling/backtracking',
  grover: '/api/scheduling/grover',
}
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms))

/** Why an algorithm cannot run on this configuration (null when it can). */
export function runBlocker(algorithm: AlgorithmKey, cfg: ProblemConfiguration) {
  if (USE_MOCK && algorithm === 'brute-force') return bruteForceBlocker(cfg)
  if (USE_MOCK && algorithm === 'grover') return groverBlocker(cfg)
  return null
}

/** Run one algorithm. Mock mode computes locally in the browser; otherwise calls the FastAPI backend. */
export async function generate(algorithm: AlgorithmKey, cfg: ProblemConfiguration, opts: GenerateOptions): Promise<GeneratorRun> {
  const configSig = JSON.stringify(cfg)
  const finishedAt = () => new Date().toISOString()
  if (!USE_MOCK) {
    const { data } = await api.post<{ result: AlgorithmResult; timetables: Timetable[] }>(ENDPOINT[algorithm], { configuration: cfg, iterations: opts.iterations ?? undefined, shots: opts.shots, simulator: opts.simulator })
    const timetables = data.timetables.filter((t) => t.valid)
    return { algorithm, result: data.result, timetables, totalValid: data.result.validSchedules, source: 'backend', configSig, finishedAt: finishedAt(), notes: [] }
  }
  await wait(350) // lets the loading state render; reported execution time is measured separately
  if (algorithm === 'grover') {
    const out = simulateGrover(cfg, opts)
    return { algorithm, ...out, source: 'local-simulation', configSig, finishedAt: finishedAt(), notes: ['Simulated with a local analytic Grover model, not Qiskit Aer.', 'Oracle marking is built by validating every basis state classically.'] }
  }
  const out = algorithm === 'brute-force' ? bruteForce(cfg) : backtracking(cfg)
  return { algorithm, ...out, source: 'local', configSig, finishedAt: finishedAt(), notes: [] }
}
