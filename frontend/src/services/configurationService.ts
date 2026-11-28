import { api, USE_MOCK } from './api'
import { sampleConfiguration } from '@/data/mockData'
import type { HealthStatus, ProblemConfiguration } from '@/types'

export async function getHealth(): Promise<HealthStatus> {
  if (USE_MOCK) return { status: 'ok', mode: 'mock' }
  const { data } = await api.get<{ status: 'ok' | 'down' }>('/api/health')
  return { status: data.status, mode: 'backend' }
}
export async function getConfiguration(): Promise<ProblemConfiguration> {
  if (USE_MOCK) return sampleConfiguration
  return (await api.get<ProblemConfiguration>('/api/configuration')).data
}
export async function saveConfiguration(cfg: ProblemConfiguration) {
  if (USE_MOCK) return cfg
  return (await api.post<ProblemConfiguration>('/api/configuration', cfg)).data
}
