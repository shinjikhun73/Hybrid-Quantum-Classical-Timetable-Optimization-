import { api } from './api'
import type { HealthStatus, ProblemConfiguration } from '@/types'

export async function getHealth(): Promise<HealthStatus> {
  const { data } = await api.get<{ status: 'ok' | 'down' }>('/api/health')
  return { status: data.status, mode: 'backend' }
}
export async function getConfiguration(): Promise<ProblemConfiguration> {
  return (await api.get<ProblemConfiguration>('/api/configuration')).data
}
export async function saveConfiguration(cfg: ProblemConfiguration) {
  return (await api.post<ProblemConfiguration>('/api/configuration', cfg)).data
}
