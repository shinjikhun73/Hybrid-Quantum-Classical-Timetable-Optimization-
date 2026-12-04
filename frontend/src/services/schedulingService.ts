import axios from 'axios'
import { api } from './api'
import { isSimulatedAlgorithm } from '@/lib/algorithms'
import { MAX_DATA_QUBITS, qubitsNeeded } from '@/lib/problemSize'
import { useUiStore } from '@/stores/uiStore'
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
/** GAS and QAOA take minutes, so they run as background jobs on the server and we poll for the result. */
const JOB_POLL_INTERVAL_MS = 3000
/** While a simulation runs, the free-tier server can take ~30 s to answer a status check (measured on Render). */
const JOB_POLL_TIMEOUT_MS = 45_000
/** A busy server may miss several polls; give up only after this many failures in a row (several minutes). */
const MAX_FAILED_POLLS = 8

interface JobStatus {
  id: string
  algorithm: 'gas' | 'qaoa'
  status: 'queued' | 'running' | 'done' | 'failed'
  result?: GasRunResponse | QaoaRunResponse
  error?: string
}

/** A background job the server reported as failed; its message comes from the backend. */
class JobFailedError extends Error {}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

/** Start a GAS or QAOA job, then poll it every few seconds until it is done or failed. */
async function runAsJob(algorithm: 'gas' | 'qaoa', body: object): Promise<GasRunResponse | QaoaRunResponse> {
  const { data: started } = await api.post<{ jobId: string }>(`/api/jobs/${algorithm}`, body)
  useUiStore.getState().quantumJobStarted()
  try {
    let failedPolls = 0
    for (;;) {
      await sleep(JOB_POLL_INTERVAL_MS)
      let job: JobStatus
      try {
        job = (await api.get<JobStatus>(`/api/jobs/${started.jobId}`, { timeout: JOB_POLL_TIMEOUT_MS })).data
        failedPolls = 0
      } catch (e) {
        // A 404 means the server restarted and lost the job; anything else may just be a slow reply.
        if (axios.isAxiosError(e) && e.response?.status === 404) throw new JobFailedError('The server restarted and lost the simulation. Please run it again.')
        failedPolls += 1
        if (failedPolls >= MAX_FAILED_POLLS) throw e
        continue
      }
      if (job.status === 'done' && job.result) return job.result
      if (job.status === 'failed') throw new JobFailedError(job.error ?? `${algorithm.toUpperCase()} run failed.`)
    }
  } finally {
    useUiStore.getState().quantumJobFinished()
  }
}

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
  // GasRunResponse and QaoaRunResponse only widen `result`, so one response type covers all solvers.
  const data: AlgorithmRunResponse | GasRunResponse | QaoaRunResponse =
    algorithm === 'gas' || algorithm === 'qaoa'
      ? await runAsJob(algorithm, body)
      : (await api.post<AlgorithmRunResponse>(ENDPOINT[algorithm], body)).data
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
  if (e instanceof JobFailedError) return e.message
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
