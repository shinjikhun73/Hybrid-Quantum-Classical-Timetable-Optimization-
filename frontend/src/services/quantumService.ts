import { api } from './api'
import type { ProblemConfiguration, QuantumResult } from '@/types'

export interface GroverRequest {
  configuration: ProblemConfiguration
  iterations?: number
  shots: number
  simulator: string
}
export const runGrover = async (req: GroverRequest) =>
  (await api.post<{ result: QuantumResult }>('/api/scheduling/grover', req)).data.result
