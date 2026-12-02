export interface SimulatorOption { id: string; label: string; needsBackend: boolean; noisy: boolean; maxQubits?: number }
export const simulators: SimulatorOption[] = [
  { id: 'aer_simulator', label: 'Qiskit Aer · ideal (no noise)', needsBackend: true, noisy: false },
  { id: 'aer_statevector', label: 'Qiskit Aer · statevector (ideal)', needsBackend: true, noisy: false },
  { id: 'aer_noisy', label: 'Qiskit Aer · noisy (depolarizing + readout)', needsBackend: true, noisy: true, maxQubits: 10 },
]
/** Two-qubit (CX) error rates offered for the noisy simulator; today's hardware is around 1e-3. */
export const cxErrorOptions = [1e-5, 1e-4, 1e-3, 1e-2]
export const readoutErrorOptions = [0, 0.005, 0.01, 0.02, 0.05]
