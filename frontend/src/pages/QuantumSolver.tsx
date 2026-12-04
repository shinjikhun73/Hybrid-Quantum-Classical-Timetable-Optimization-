import { useEffect, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import PageHeader from '@/components/shared/PageHeader'
import GasConfigCard from '@/components/quantum/GasConfigCard'
import EncodingExplorer from '@/components/quantum/EncodingExplorer'
import GasCircuitCard from '@/components/quantum/GasCircuitCard'
import GasResultsSection from '@/components/quantum/GasResultsSection'
import { qubitsNeeded } from '@/lib/problemSize'
import { apiErrorMessage, generate, runBlocker } from '@/services/schedulingService'
import { useConfigurationStore } from '@/stores/configurationStore'
import { useGeneratorStore } from '@/stores/generatorStore'
import { toast } from '@/stores/toastStore'
import { useExperimentStore } from '@/stores/experimentStore'
import type { GasResult } from '@/types'

export default function QuantumSolver() {
  const config = useConfigurationStore((s) => s.config)
  const g = useGeneratorStore()
  const qubits = qubitsNeeded(config)
  const [bits, setBits] = useState('')
  const [roundsWithoutImprovement, setRoundsWithoutImprovement] = useState(6)
  const [seed, setSeed] = useState<number | null>(null)
  const [selectedRound, setSelectedRound] = useState<number | null>(null)
  const resultsRef = useRef<HTMLDivElement>(null)
  const scrollToResults = () => {
    requestAnimationFrame(() => resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
  }
  useEffect(() => setBits('0'.repeat(qubits)), [qubits])
  const effectiveBits = bits.length === qubits ? bits : '0'.repeat(qubits)
  const blocker = runBlocker('gas', config)

  const record = useExperimentStore((s) => s.record)
  const run = useMutation({
    mutationFn: () => generate('gas', config, { roundsWithoutImprovement, seed: seed ?? undefined, shots: 1 }),
    onMutate: scrollToResults,
    onSuccess: (r) => {
      const result = r.result as GasResult
      g.putRun(r)
      setSelectedRound(result.rounds.at(-1)?.round ?? null)
      record(config, [r], `GAS · ${result.circuitRuns} rounds`)
      g.setActive('gas')
      toast.success(result.validSchedules > 0 ? `GAS finished with a valid timetable at cost ${result.bestCost}.` : 'GAS finished without finding a valid timetable.')
      scrollToResults()
    },
    onError: (e) => {
      toast.error(apiErrorMessage(e, 'GAS run failed. Check the backend connection.'))
      scrollToResults()
    },
  })
  const gasRun = g.runs.gas
  const result = gasRun?.result as GasResult | undefined
  const stale = !!gasRun && gasRun.configSig !== JSON.stringify(config)
  const activeRound = result?.rounds.find((round) => round.round === selectedRound) ?? result?.rounds.at(-1)

  return (
    <>
      <PageHeader title="Grover Adaptive Search (GAS)" description="Improve timetable cost through an adaptive threshold oracle. Inspect each circuit round and its measured result." />
      <div className="space-y-6">
        <GasConfigCard dataQubits={qubits} searchSpace={2 ** qubits} costQubits={result?.costQubits ?? null}
          roundsWithoutImprovement={roundsWithoutImprovement} onRoundsWithoutImprovement={setRoundsWithoutImprovement}
          seed={seed} onSeed={setSeed} running={run.isPending} hasResult={!!gasRun} blocker={blocker} onRun={() => run.mutate()}
          onReset={() => { g.removeRun('gas'); run.reset(); setSelectedRound(null); setBits('0'.repeat(qubits)); toast.info('GAS run reset') }} />
        <EncodingExplorer config={config} bits={effectiveBits} onBits={setBits} />
        <GasCircuitCard config={config} dataQubits={qubits} costQubits={result?.costQubits ?? null}
          rounds={result?.rounds ?? []} selectedRound={activeRound} onSelectRound={setSelectedRound} />
        <div ref={resultsRef} className="scroll-mt-24">
          <GasResultsSection config={config} run={gasRun} stale={stale} pending={run.isPending}
            error={run.isError ? apiErrorMessage(run.error, 'GAS run failed. Check the backend connection.') : null}
            selectedRound={activeRound} onSelectRound={setSelectedRound} onSelectBits={setBits} />
        </div>
      </div>
    </>
  )
}
