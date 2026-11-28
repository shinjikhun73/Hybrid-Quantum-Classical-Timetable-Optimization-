import { api } from './api'
import type { ProblemConfiguration, QuantumResult } from '@/types'

export interface GroverRequest {
  configuration: ProblemConfiguration
  iterations?: number
  shots: number
  simulator: string
}
export const runGrover = async (req: GroverRequest) =>
  (await api.post<QuantumResult>('/api/scheduling/grover', req)).data
