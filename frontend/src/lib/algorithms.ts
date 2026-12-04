import type { AlgorithmKey, AlgorithmResult, DataOrigin, GasResult, QaoaResult, QuantumResult } from '@/types'
export const algorithmMeta: Record<AlgorithmKey, { label: string; color: string; effortLabel: string }> = {
  'brute-force': { label: 'Brute Force', color: '#64748B', effortLabel: 'Candidate evaluations' },
  backtracking: { label: 'Backtracking', color: '#315FE8', effortLabel: 'Search nodes' },
  'branch-and-bound': { label: 'Branch and Bound', color: '#167D8D', effortLabel: 'Search nodes' },
  grover: { label: "Grover's Algorithm", color: '#8065E8', effortLabel: 'Oracle queries' },
  gas: { label: 'Grover Adaptive Search', color: '#7154C8', effortLabel: 'Oracle queries' },
  qaoa: { label: 'QAOA', color: '#AA579A', effortLabel: 'Circuit runs' },
}

export const isQuantum = (r: AlgorithmResult): r is QuantumResult => 'measurements' in r
export const isGasResult = (r: AlgorithmResult | undefined): r is GasResult => r?.algorithm === 'gas' && 'rounds' in r
export const isQaoaResult = (r: AlgorithmResult | undefined): r is QaoaResult => r?.algorithm === 'qaoa' && 'validRate' in r
export const isSimulatedAlgorithm = (algorithm: AlgorithmKey) => algorithm === 'grover' || algorithm === 'gas' || algorithm === 'qaoa'
export const originBadge = (_o: DataOrigin) => ({ tone: 'actual' as const, label: 'Backend result' })
export const COMPARISON_ALGORITHMS: AlgorithmKey[] = ['brute-force', 'branch-and-bound', 'gas', 'qaoa']
export const ALGORITHMS: AlgorithmKey[] = ['brute-force', 'backtracking', 'grover']
