import { useEffect, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import PageHeader from '@/components/shared/PageHeader'
import QuantumConfigCard from '@/components/quantum/QuantumConfigCard'
import EncodingExplorer from '@/components/quantum/EncodingExplorer'
import CircuitCard from '@/components/quantum/CircuitCard'
import ResultsSection from '@/components/quantum/ResultsSection'
import { qubitsNeeded } from '@/lib/problemSize'
import { simulators } from '@/lib/simulators'
import { apiErrorMessage, generate, runBlocker } from '@/services/schedulingService'
import { useConfigurationStore } from '@/stores/configurationStore'
import { useGeneratorStore } from '@/stores/generatorStore'
import { toast } from '@/stores/toastStore'
import { useExperimentStore } from '@/stores/experimentStore'
import type { QuantumResult } from '@/types'

export default function QuantumSolver() {
  const config = useConfigurationStore((s) => s.config)
  const g = useGeneratorStore()
  const qubits = qubitsNeeded(config)
  const [bits, setBits] = useState('')
  useEffect(() => setBits('0'.repeat(qubits)), [qubits])
  const effectiveBits = bits.length === qubits ? bits : '0'.repeat(qubits)

  const blockedByLimit = runBlocker('grover', config)
  const sim = simulators.find((s) => s.id === g.simulator)
  const noisyLimit = sim?.noisy && sim.maxQubits && qubits > sim.maxQubits
    ? `The noisy simulator is limited to ${sim.maxQubits} qubits (it stores a 2^n × 2^n density matrix); this problem needs ${qubits}. Use the seed dataset (8 qubits) or remove courses, or pick an ideal simulator.`
    : null
  const blocker = blockedByLimit ?? noisyLimit

  const record = useExperimentStore((s) => s.record)
  const run = useMutation({
    mutationFn: () => generate('grover', config, { iterations: g.iterations, shots: g.shots, simulator: g.simulator, cxError: g.cxError, readoutError: g.readoutError }),
    onSuccess: (r) => { g.putRun(r); record(config, [r], `Quantum · ${(r.result as QuantumResult).iterations} iterations`); g.setActive('grover'); toast.success(`Simulation finished: ${r.totalValid} valid schedule${r.totalValid === 1 ? '' : 's'} measured`) },
    onError: (e) => toast.error(apiErrorMessage(e, 'Simulation failed. Check the backend connection.')),
  })
  const groverRun = g.runs.grover
  const q = groverRun?.result as QuantumResult | undefined
  const stale = !!groverRun && groverRun.configSig !== JSON.stringify(config)
  // How many states the oracle marks, and the matching optimal iteration count, are reported
  // by the backend after a run; the frontend never enumerates the search space itself.
  const effectiveIterations = g.iterations ?? q?.iterations ?? 0

  return (
    <>
      <PageHeader title="Quantum Solver" description="Encode the timetable problem in qubits, configure Grover's algorithm and inspect decoded measurement results." />
      <div className="space-y-6">
        <QuantumConfigCard qubits={qubits} space={2 ** qubits} marked={q?.markedStates ?? null} optimal={q?.optimalIterations ?? null}
          iterations={g.iterations} onIterations={g.setIterations} shots={g.shots} onShots={g.setShots} simulator={g.simulator} onSimulator={g.setSimulator}
          noisy={!!sim?.noisy} cxError={g.cxError} onCxError={g.setCxError} readoutError={g.readoutError} onReadoutError={g.setReadoutError}
          running={run.isPending} hasResult={!!groverRun} blocker={blocker} onRun={() => run.mutate()}
          onReset={() => { g.removeRun('grover'); run.reset(); setBits('0'.repeat(qubits)); toast.info('Simulation reset') }} />
        <EncodingExplorer config={config} bits={effectiveBits} onBits={setBits} />
        <CircuitCard config={config} qubits={qubits} iterations={effectiveIterations} circuitText={q?.circuitText} />
        <ResultsSection config={config} run={groverRun} stale={stale} bits={effectiveBits} onSelect={setBits} />
      </div>
    </>
  )
}
