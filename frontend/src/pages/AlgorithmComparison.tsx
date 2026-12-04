import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Download, Info, Loader2, Play } from 'lucide-react'
import PageHeader from '@/components/shared/PageHeader'
import { Card } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import { Badge } from '@/components/shared/Badge'
import EmptyState from '@/components/shared/EmptyState'
import ComparisonTable from '@/components/comparison/ComparisonTable'
import { DiscoveryChart, EffortChart, SuccessChart, TimeChart } from '@/components/charts/ComparisonCharts'
import { algorithmMeta, ALGORITHMS, isSimulatedAlgorithm, originBadge } from '@/lib/algorithms'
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
  ['backtracking', 'A search node is one partial assignment tested while building a schedule course by course.'],
  ['grover', 'An oracle query is one application of the Grover oracle. There is one per iteration.'],
]

export default function AlgorithmComparison() {
  const config = useConfigurationStore((s) => s.config)
  const { iterations, shots, simulator } = useGeneratorStore()
  const record = useExperimentStore((s) => s.record)
  const { experiments, isLoading } = useAllExperiments()
  const CLASSICAL: AlgorithmKey[] = ['brute-force', 'backtracking']
  const comparable = experiments.filter((e) => CLASSICAL.every((a) => e.results.some((r) => r.algorithm === a)))
  const [selId, setSelId] = useState<string | null>(null)
  const exp = comparable.find((e) => e.id === selId) ?? comparable[0]
  const res: Partial<Record<AlgorithmKey, AlgorithmResult>> = {}
  exp?.results.forEach((r) => { res[r.algorithm] ??= r })

  const errors = configurationIssues(config).filter((i) => i.level === 'error')
  const blockers = ALGORITHMS.map((a) => runBlocker(a, config)).filter(Boolean)
  const run = useMutation({
    mutationFn: () => generateAvailable(ALGORITHMS, config, { iterations, shots, simulator }),
    onSuccess: ({ runs, skipped }) => {
      const e = record(config, runs, 'Comparison run'); setSelId(e.id); toast.success(`Comparison ${e.id} recorded`)
      if (skipped.length) toast.info(`${skipped.map((k) => algorithmMeta[k].label).join(', ')} not available on the backend yet; compared classical only.`)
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
      <PageHeader title="Algorithm Comparison" description="Side-by-side results for brute force, backtracking and Grover's algorithm on the same problem."
        action={<Button variant="primary" disabled={run.isPending || errors.length > 0 || blockers.length > 0} onClick={() => run.mutate()}>{run.isPending ? <Loader2 className="size-4 animate-spin" /> : <Play className="size-4" />}{run.isPending ? 'Running…' : 'Run comparison on current configuration'}</Button>} />

      <div className="mb-6 flex gap-3 rounded-xl border border-[#DDD5FA] bg-[#F9F8FE] p-4 text-sm">
        <Info className="mt-0.5 size-4 shrink-0 text-quantum" />
        <div className="space-y-2">
          <p><span className="font-semibold">Small-scale simulation.</span> With a few hundred states a classical computer finishes in milliseconds, and the Grover result is simulated on classical hardware. This does not demonstrate practical quantum advantage. Grover's theoretical benefit is a quadratic reduction in oracle queries (about √N), which matters only at far larger scales on fault-tolerant hardware.</p>
          <ul className="grid gap-1 text-xs text-muted md:grid-cols-3">{DEFS.map(([k, t]) => <li key={k}><span className="font-medium text-ink">{algorithmMeta[k].effortLabel}:</span> {t}</li>)}</ul>
        </div>
      </div>

      {isLoading ? <Card><div className="flex items-center justify-center gap-2 p-14 text-sm text-muted"><Loader2 className="size-4 animate-spin" />Loading experiments…</div></Card>
      : !exp ? <Card><EmptyState icon={GitCompare} title="No comparison available" text="Run a comparison on the current configuration to see all three algorithms side by side." /></Card>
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

          <div className="grid gap-4 md:grid-cols-3">
            {ALGORITHMS.map((a) => { const r = res[a]; return (
              <Card key={a} className="p-5" >
                <div className="mb-3 flex items-center gap-2 text-sm font-semibold"><span className="size-2.5 rounded-full" style={{ background: algorithmMeta[a].color }} />{algorithmMeta[a].label}</div>
                {!r ? <p className="text-sm text-muted">No result in this experiment. Run the comparison again to include it.</p> : <>
                <p className="text-3xl font-semibold tracking-tight">{r.validSchedules}<span className="ml-1 text-sm font-normal text-muted">valid schedules</span></p>
                <dl className="mt-3 space-y-1.5 text-xs">
                  <div className="flex justify-between"><dt className="text-muted">{isSimulatedAlgorithm(a) ? 'Simulated execution time' : 'Execution time'}</dt><dd className="font-medium">{r.executionMs.toFixed(2)} ms</dd></div>
                  <div className="flex justify-between"><dt className="text-muted">{algorithmMeta[a].effortLabel}</dt><dd className="font-medium">{r.effort.toLocaleString()}</dd></div>
                  {a === 'grover' && <div className="flex justify-between"><dt className="text-muted">Iterations</dt><dd className="font-medium">{r.iterations ?? 'n/a'}</dd></div>}
                  {a === 'grover' && <div className="flex justify-between"><dt className="text-muted">Success probability</dt><dd className="font-medium">{r.successProbability !== undefined ? `${(r.successProbability * 100).toFixed(1)}%` : 'n/a'}</dd></div>}
                </dl>
                </>}
              </Card>
            ) })}
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <TimeChart res={res} /><EffortChart res={res} />
            <DiscoveryChart res={res} /><SuccessChart res={res} />
          </div>
          <ComparisonTable res={res} />
        </div>
      )}
    </>
  )
}
