import type { AlgorithmKey, AlgorithmResult, DataOrigin, QuantumResult } from '@/types'
export const algorithmMeta: Record<AlgorithmKey, { label: string; color: string; effortLabel: string }> = {
  'brute-force': { label: 'Brute Force', color: '#64748B', effortLabel: 'Candidate evaluations' },
  backtracking: { label: 'Backtracking', color: '#315FE8', effortLabel: 'Search nodes' },
  grover: { label: "Grover's Algorithm", color: '#8065E8', effortLabel: 'Oracle queries' },
}

export const isQuantum = (r: AlgorithmResult): r is QuantumResult => 'measurements' in r
export const originBadge = (o: DataOrigin) =>
  o === 'demo' ? { tone: 'demo' as const, label: 'Demonstration data' } : o === 'local' ? { tone: 'actual' as const, label: 'Actual · local run' } : { tone: 'actual' as const, label: 'Actual · backend' }
export const ALGORITHMS: AlgorithmKey[] = ['brute-force', 'backtracking', 'grover']
