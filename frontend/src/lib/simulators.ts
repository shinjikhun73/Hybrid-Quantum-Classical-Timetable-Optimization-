export interface SimulatorOption { id: string; label: string; needsBackend: boolean }
export const simulators: SimulatorOption[] = [
  { id: 'aer_simulator', label: 'Qiskit Aer · aer_simulator', needsBackend: true },
  { id: 'aer_statevector', label: 'Qiskit Aer · statevector', needsBackend: true },
  { id: 'local', label: 'Local state-vector model (browser)', needsBackend: false },
]
