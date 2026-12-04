import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Download, Info, Loader2, Play } from 'lucide-react'
import PageHeader from '@/components/shared/PageHeader'
import { Card } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import { Badge } from '@/components/shared/Badge'
import EmptyState from '@/components/shared/EmptyState'
import ComparisonTable from '@/components/comparison/ComparisonTable'
import { DiscoveryChart, EffortChart, OutcomeChart, TimeChart } from '@/components/charts/ComparisonCharts'
import { algorithmMeta, COMPARISON_ALGORITHMS, isGasResult, isQaoaResult, isSimulatedAlgorithm, originBadge } from '@/lib/algorithms'
import { download, experimentsToCsv } from '@/lib/export'
import { configurationIssues } from '@/lib/validation'
import { useAllExperiments } from '@/hooks/useAllExperiments'
import { apiErrorMessage, generateAvailable, runBlocker } from '@/services/schedulingService'
import { useConfigurationStore } from '@/stores/configurationStore'
import { useExperimentStore } from '@/stores/experimentStore'
import { useGeneratorStore } from '@/stores/generatorStore'
import { toast } from '@/stores/toastStore'
import { GitCompare } from 'lucide-react'
import type { AlgorithmKey, AlgorithmResult } from '@/types'

const DEFS: [AlgorithmKey, string][] = [
  ['brute-force', 'A candidate evaluation is one full constraint check of a complete schedule.'],
  ['branch-and-bound', 'A search node is a partial assignment explored while pruning branches that cannot improve the solution.'],
  ['gas', 'An oracle query is one threshold-oracle application. Each adaptive circuit round measures one candidate.'],
  ['qaoa', 'A circuit run executes a parameterized QAOA circuit; valid rate is the share of measured schedules that pass constraints.'],
]

export default function AlgorithmComparison() {
  const config = useConfigurationStore((s) => s.config)
  const { iterations, shots, simulator } = useGeneratorStore()
  const record = useExperimentStore((s) => s.record)
  const { experiments, isLoading } = useAllExperiments()
  const comparable = experiments.filter((e) => new Set(e.results.filter((r) => COMPARISON_ALGORITHMS.includes(r.algorithm)).map((r) => r.algorithm)).size >= 2)
  const [selId, setSelId] = useState<string | null>(null)
  const exp = comparable.find((e) => e.id === selId) ?? comparable[0]
  const res: Partial<Record<AlgorithmKey, AlgorithmResult>> = {}
  exp?.results.forEach((r) => { res[r.algorithm] ??= r })

  const errors = configurationIssues(config).filter((i) => i.level === 'error')
  const blockedAlgorithms = COMPARISON_ALGORITHMS.flatMap((algorithm) => {
    const reason = runBlocker(algorithm, config)
    return reason ? [{ algorithm, reason }] : []
  })
  const availableAlgorithms = COMPARISON_ALGORITHMS.filter((algorithm) => !runBlocker(algorithm, config))
  const run = useMutation({
    mutationFn: () => generateAvailable(availableAlgorithms, config, { iterations, shots, simulator }),
    onSuccess: ({ runs, skipped }) => {
      const e = record(config, runs, 'Comparison run'); setSelId(e.id); toast.success(`Comparison ${e.id} recorded`)
      if (blockedAlgorithms.length) toast.info(`${blockedAlgorithms.map(({ algorithm }) => algorithmMeta[algorithm].label).join(', ')} skipped for this problem size.`)
      if (skipped.length) toast.info(`${skipped.map((k) => algorithmMeta[k].label).join(', ')} not implemented on the backend yet.`)
    },
    onError: (e) => toast.error(apiErrorMessage(e, 'Comparison failed. Check the configuration or backend connection.')),
  })
  const exportExp = (kind: 'csv' | 'json') => {
    if (!exp) return
    kind === 'csv' ? download(`${exp.id}-comparison.csv`, experimentsToCsv([exp]), 'text/csv') : download(`${exp.id}-comparison.json`, JSON.stringify(exp, null, 2), 'application/json')
    toast.success(`Exported ${exp.id} as ${kind.toUpperCase()}`)
  }

  return (
    <>
      <PageHeader title="Algorithm Comparison" description="Compare Brute Force, Branch and Bound, Grover Adaptive Search, and QAOA on the same timetable problem."
        action={<Button variant="primary" disabled={run.isPending || errors.length > 0 || availableAlgorithms.length === 0} onClick={() => run.mutate()}>{run.isPending ? <Loader2 className="size-4 animate-spin" /> : <Play className="size-4" />}{run.isPending ? 'Running…' : blockedAlgorithms.length ? 'Run available comparison' : 'Run comparison on current configuration'}</Button>} />

      <div className="mb-6 flex gap-3 rounded-xl border border-[#DDD5FA] bg-[#F9F8FE] p-4 text-sm">
        <Info className="mt-0.5 size-4 shrink-0 text-quantum" />
        <div className="space-y-2">
          <p><span className="font-semibold">Compare solver behavior, not just runtime.</span> Brute Force checks the full search space, while Branch and Bound prunes partial assignments. GAS and QAOA are quantum algorithms simulated on classical hardware; their timings are simulator timings, not evidence of quantum-hardware speedup.</p>
          <ul className="grid gap-2 text-xs text-muted md:grid-cols-2 xl:grid-cols-4">{DEFS.map(([k, t]) => <li key={k}><span className="font-medium text-ink">{algorithmMeta[k].effortLabel} · {algorithmMeta[k].label}:</span> {t}</li>)}</ul>
          {blockedAlgorithms.length > 0 && <p className="text-xs text-[#7A5210]">Unavailable for this configuration: {blockedAlgorithms.map(({ algorithm, reason }) => `${algorithmMeta[algorithm].label} — ${reason}`).join(' ')}</p>}
        </div>
      </div>

      {isLoading ? <Card><div className="flex items-center justify-center gap-2 p-14 text-sm text-muted"><Loader2 className="size-4 animate-spin" />Loading experiments…</div></Card>
      : !exp ? <Card><EmptyState icon={GitCompare} title="No comparison available" text="Run a comparison on the current configuration to compare the available solvers side by side." /></Card>
      : (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-sm">Experiment
              <select value={exp.id} onChange={(e) => setSelId(e.target.value)} className="rounded-lg border border-line bg-white px-3 py-2 text-sm outline-none focus:border-primary">
                {comparable.map((e) => <option key={e.id} value={e.id}>{e.id} · {e.label} · {new Date(e.createdAt).toLocaleDateString('en-GB')}</option>)}
              </select>
            </label>
            <Badge tone={originBadge(exp.origin).tone}>{originBadge(exp.origin).label}</Badge>
            <span className="text-xs text-muted">{exp.courses} courses · {exp.slots} slots · {exp.searchSpace} states</span>
            <div className="ml-auto flex gap-2">
              <Button onClick={() => exportExp('csv')}><Download className="size-4" />CSV</Button>
              <Button onClick={() => exportExp('json')}><Download className="size-4" />JSON</Button>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {COMPARISON_ALGORITHMS.map((a) => { const r = res[a]; const gas = isGasResult(r) ? r : null; const qaoa = isQaoaResult(r) ? r : null; return (
              <Card key={a} className="p-5" >
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold"><span className="size-2.5 rounded-full" style={{ background: algorithmMeta[a].color }} />{algorithmMeta[a].label}</div>
                {!r ? <p className="text-sm text-muted">No result in this experiment. Run the comparison again to include it.</p> : <>
                <p className="text-3xl font-semibold tracking-tight">{r.validSchedules}<span className="ml-1 text-sm font-normal text-muted">valid schedules</span></p>
                <dl className="mt-3 space-y-1.5 text-xs">
                  <div className="flex justify-between"><dt className="text-muted">{isSimulatedAlgorithm(a) ? 'Simulated execution time' : 'Execution time'}</dt><dd className="font-medium">{r.executionMs.toFixed(2)} ms</dd></div>
                  <div className="flex justify-between"><dt className="text-muted">{algorithmMeta[a].effortLabel}</dt><dd className="font-medium">{r.effort.toLocaleString()}</dd></div>
                  {r.bestCost != null && <div className="flex justify-between"><dt className="text-muted">Best cost</dt><dd className="font-medium">{r.bestCost}</dd></div>}
                  {gas && <div className="flex justify-between"><dt className="text-muted">Circuit rounds</dt><dd className="font-medium">{gas.circuitRuns}</dd></div>}
                  {qaoa && <>
                    <div className="flex justify-between"><dt className="text-muted">QAOA layers</dt><dd className="font-medium">{qaoa.layers}</dd></div>
                    <div className="flex justify-between"><dt className="text-muted">Valid rate</dt><dd className="font-medium">{(qaoa.validRate * 100).toFixed(1)}%</dd></div>
                  </>}
                </dl>
                </>}
              </Card>
            ) })}
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <TimeChart res={res} /><EffortChart res={res} />
            <DiscoveryChart res={res} /><OutcomeChart res={res} />
          </div>
          <ComparisonTable res={res} />
        </div>
      )}
    </>
  )
}
