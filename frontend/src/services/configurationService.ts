import { api } from './api'
import type { HealthStatus, ProblemConfiguration } from '@/types'

/** A busy free-tier server can take a while to answer, so health gets more than the default 15 s. */
const HEALTH_TIMEOUT_MS = 30_000

export async function getHealth(): Promise<HealthStatus> {
  const { data } = await api.get<{ status: 'ok' | 'down' }>('/api/health', { timeout: HEALTH_TIMEOUT_MS })
  return { status: data.status, mode: 'backend' }
}
export async function getConfiguration(): Promise<ProblemConfiguration> {
  return (await api.get<ProblemConfiguration>('/api/configuration')).data
}
export async function saveConfiguration(cfg: ProblemConfiguration) {
  return (await api.post<ProblemConfiguration>('/api/configuration', cfg)).data
}

export interface DatasetInfo { id: string; name: string; courses: number; timeSlots: number; qubits: number; active: boolean }
/** The free Render server sleeps when idle and needs up to ~60 s to wake, so dataset requests may wait that long. */
const DATASET_TIMEOUT_MS = 60_000

export async function getDatasets(): Promise<DatasetInfo[]> {
  return (await api.get<DatasetInfo[]>('/api/datasets', { timeout: DATASET_TIMEOUT_MS })).data
}
export async function getDataset(id: string): Promise<ProblemConfiguration> {
  return (await api.get<ProblemConfiguration>(`/api/datasets/${id}`, { timeout: DATASET_TIMEOUT_MS })).data
}
/** Send an uploaded CSV file's text to the backend, which turns it into a dataset (or answers 422 with the reason). */
export async function uploadCsvDataset(csv: string): Promise<ProblemConfiguration> {
  return (await api.post<ProblemConfiguration>('/api/datasets/csv', { csv })).data
}
