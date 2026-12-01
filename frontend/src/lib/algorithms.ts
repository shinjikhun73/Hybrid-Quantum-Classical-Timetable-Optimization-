import type { AlgorithmKey, AlgorithmResult, DataOrigin, QuantumResult } from '@/types'
export const algorithmMeta: Record<AlgorithmKey, { label: string; color: string; effortLabel: string }> = {
  'brute-force': { label: 'Brute Force', color: '#64748B', effortLabel: 'Candidate evaluations' },
  backtracking: { label: 'Backtracking', color: '#315FE8', effortLabel: 'Search nodes' },
  grover: { label: "Grover's Algorithm", color: '#8065E8', effortLabel: 'Oracle queries' },
}

export const isQuantum = (r: AlgorithmResult): r is QuantumResult => 'measurements' in r
export const originBadge = (_o: DataOrigin) => ({ tone: 'actual' as const, label: 'Backend result' })
export const ALGORITHMS: AlgorithmKey[] = ['brute-force', 'backtracking', 'grover']
