import { useMemo, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { BarChart3, Download, FlaskConical, Loader2, Search, Trash2, Waves } from 'lucide-react'
import PageHeader from '@/components/shared/PageHeader'
import { Card, CardHeader } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import Modal from '@/components/shared/Modal'
import { Badge } from '@/components/shared/Badge'
import EmptyState from '@/components/shared/EmptyState'
import KpiCard from '@/components/dashboard/KpiCard'
import { AvgTimeChart, DistributionChart, IterationChart, TrendChart, ValidShareChart } from '@/components/charts/AnalyticsCharts'
import { algorithmMeta, isQuantum, originBadge } from '@/lib/algorithms'
import { download, experimentRecords, experimentsToCsv } from '@/lib/export'
import { groverBlocker } from '@/lib/groverSim'
import { cn, fmt } from '@/lib/utils'
import { useAllExperiments } from '@/hooks/useAllExperiments'
import { generate } from '@/services/schedulingService'
import { useConfigurationStore } from '@/stores/configurationStore'
import { useExperimentStore } from '@/stores/experimentStore'
import { useGeneratorStore } from '@/stores/generatorStore'
import { toast } from '@/stores/toastStore'
import type { GeneratorRun, QuantumResult } from '@/types'

type OriginFilter = 'all' | 'actual' | 'demo'

export default function Analytics() {
  const config = useConfigurationStore((s) => s.config)
  const { shots, simulator } = useGeneratorStore()
  const record = useExperimentStore((s) => s.record)
  const clear = useExperimentStore((s) => s.clear)
  const recordedCount = useExperimentStore((s) => s.experiments.length)
  const { experiments, isLoading } = useAllExperiments()
  const [origin, setOrigin] = useState<OriginFilter>('all')
  const [query, setQuery] = useState('')
  const [selId, setSelId] = useState<string | null>(null)
  const [distId, setDistId] = useState<string | null>(null)
  const [showAll, setShowAll] = useState(false)
  const [confirmClear, setConfirmClear] = useState(false)

  const filtered = useMemo(() => experiments.filter((e) => (origin === 'all' || (origin === 'demo') === (e.origin === 'demo')) && (!query.trim() || `${e.id} ${e.label}`.toLowerCase().includes(query.toLowerCase()))), [experiments, origin, query])
  const actual = experiments.filter((e) => e.origin !== 'demo')
  const records = experimentRecords(filtered)
  const withDist = filtered.filter((e) => e.results.some((r) => isQuantum(r) && r.measurements.length))
  const dist = withDist.find((e) => e.id === distId) ?? withDist[0]
  const distResult = dist?.results.find((r): r is QuantumResult => isQuantum(r) && r.measurements.length > 0)
  const selected = filtered.find((e) => e.id === selId)

  const sweepBlocker = groverBlocker(config)
  const sweep = useMutation({
    mutationFn: async () => {
      const first = await generate('grover', config, { iterations: null, shots, simulator })
      const opt = (first.result as QuantumResult).optimalIterations ?? 1
      const runs: GeneratorRun[] = []
      for (let k = 0; k <= Math.min(2 * opt + 2, 12); k++) runs.push(await generate('grover', config, { iterations: k, shots, simulator }))
      return runs
    },
    onSuccess: (runs) => { const e = record(config, runs, `Iteration sweep · k = 0–${runs.length - 1}`); toast.success(`Recorded ${e.id} with ${runs.length} Grover runs`) },
    onError: () => toast.error('Iteration sweep failed.'),
  })

  const exportAs = (kind: 'csv' | 'json') => {
    if (kind === 'csv') download('experiments.csv', experimentsToCsv(filtered), 'text/csv')
    else download('experiments.json', JSON.stringify(filtered, null, 2), 'application/json')
    toast.success(`Exported ${filtered.length} experiment${filtered.length === 1 ? '' : 's'} as ${kind.toUpperCase()}`)
  }
  const grover = actual.flatMap((e) => e.results).filter((r) => r.algorithm === 'grover' && r.successProbability !== undefined)

  if (isLoading) return <Card><div className="flex items-center justify-center gap-2 p-14 text-sm text-muted"><Loader2 className="size-4 animate-spin" />Loading experiments…</div></Card>

  return (
    <>
      <PageHeader title="Analytics & Results" description="Experiment history, performance trends and Grover iteration studies. Demonstration and actual results are always labelled."
        action={<div className="flex flex-wrap gap-2">
          <Button disabled={filtered.length === 0} onClick={() => exportAs('csv')}><Download className="size-4" />Export CSV</Button>
          <Button disabled={filtered.length === 0} onClick={() => exportAs('json')}><Download className="size-4" />Export JSON</Button>
        </div>} />

      <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <KpiCard label="Experiments" value={experiments.length} icon={FlaskConical} />
        <KpiCard label="Actual runs" value={actual.length} hint="Local or backend" icon={BarChart3} accent="text-success bg-[#E7F7F0]" />
        <KpiCard label="Demonstration records" value={experiments.length - actual.length} icon={FlaskConical} accent="text-warning bg-[#FFF6E5]" />
        <KpiCard label="Avg Grover success" value={grover.length ? `${((grover.reduce((s, r) => s + (r.successProbability ?? 0), 0) / grover.length) * 100).toFixed(0)}%` : 'n/a'} hint={grover.length ? `Theoretical, ${grover.length} actual run${grover.length > 1 ? 's' : ''}` : 'No actual Grover runs'} icon={Waves} accent="text-quantum bg-[#F1EEFD]" />
      </div>

      <div className="mb-6 flex flex-wrap items-center gap-3">
        <div role="radiogroup" aria-label="Origin" className="inline-flex rounded-lg border border-line bg-white p-1 text-sm">
          {(['all', 'actual', 'demo'] as const).map((o) => (
            <button key={o} role="radio" aria-checked={origin === o} onClick={() => setOrigin(o)} className={cn('rounded-md px-3 py-1.5 font-medium capitalize transition-colors', origin === o ? 'bg-primary text-white' : 'text-muted hover:bg-surface')}>{o === 'demo' ? 'Demonstration' : o}</button>
          ))}
        </div>
        <div className="relative min-w-[200px] flex-1 sm:max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search experiments" placeholder="Search experiments…" className="w-full rounded-lg border border-line bg-white py-2 pl-9 pr-3 text-sm outline-none focus:border-primary" />
        </div>
        <div className="ml-auto">
          <Button disabled={recordedCount === 0} onClick={() => setConfirmClear(true)}><Trash2 className="size-4" />Clear recorded runs</Button>
        </div>
      </div>

      {filtered.length === 0 ? (
        <Card><EmptyState icon={FlaskConical} title="No experiments match" text={experiments.length === 0 ? 'Run an algorithm from the Timetable Generator or Quantum Solver to record an experiment.' : 'Change the origin filter or search term.'} /></Card>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <Card><CardHeader title="Performance trends" subtitle="Execution time per experiment (latest 20)" /><div className="p-5"><TrendChart exps={filtered} /></div></Card>
            <Card><CardHeader title="Algorithm performance" subtitle="Average execution time. Effort units differ and are not averaged." /><div className="p-5"><AvgTimeChart exps={filtered} /></div></Card>
            <Card><CardHeader title="Valid schedule percentages" subtitle="Share of the search space that is valid, and share of Grover shots that were valid" /><div className="p-5"><ValidShareChart exps={filtered} /></div></Card>
            <Card>
              <CardHeader title="Grover iteration experiments" subtitle="Success probability by iteration count"
                action={<Button disabled={sweep.isPending || !!sweepBlocker} title={sweepBlocker ?? undefined} onClick={() => sweep.mutate()}>{sweep.isPending ? <Loader2 className="size-4 animate-spin" /> : <Waves className="size-4" />}{sweep.isPending ? 'Sweeping…' : 'Run iteration sweep'}</Button>} />
              <div className="p-5"><IterationChart exps={filtered} /></div>
            </Card>
          </div>

          <Card>
            <CardHeader title="Measurement distributions" subtitle="Top measured states from a stored quantum simulation"
              action={withDist.length > 0 && <select aria-label="Experiment" value={dist?.id} onChange={(e) => setDistId(e.target.value)} className="rounded-lg border border-line bg-white px-3 py-1.5 text-sm">{withDist.map((e) => <option key={e.id} value={e.id}>{e.id} · {e.label}</option>)}</select>} />
            <div className="p-5"><DistributionChart result={distResult} /></div>
          </Card>

          <Card>
            <CardHeader title="Experiment history" subtitle="Select a row for details" />
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="bg-surface text-xs text-muted"><tr>{['ID', 'Experiment', 'Date', 'Search space', 'Algorithms', 'Source'].map((h) => <th key={h} className="px-4 py-2.5 font-medium">{h}</th>)}</tr></thead>
                <tbody>
                  {filtered.map((e) => (
                    <tr key={e.id} onClick={() => setSelId(e.id === selId ? null : e.id)} className={cn('cursor-pointer border-t border-line transition-colors hover:bg-surface', e.id === selId && 'bg-primary-soft')}>
                      <td className="px-4 py-3 font-mono text-xs">{e.id}</td>
                      <td className="px-4 py-3">{e.label}</td>
                      <td className="px-4 py-3 text-muted">{new Date(e.createdAt).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}</td>
                      <td className="px-4 py-3">{fmt(e.searchSpace)}</td>
                      <td className="px-4 py-3 text-muted">{[...new Set(e.results.map((r) => algorithmMeta[r.algorithm].label))].join(', ')}</td>
                      <td className="px-4 py-3"><Badge tone={originBadge(e.origin).tone}>{originBadge(e.origin).label}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {selected && (
              <div className="border-t border-line bg-surface/60 p-5 text-sm">
                <p className="mb-3 font-semibold">{selected.id} · {selected.label} <span className="font-normal text-muted">({selected.courses} courses, {selected.slots} slots)</span></p>
                <div className="grid gap-3 md:grid-cols-3">
                  {selected.results.slice(0, 9).map((r, i) => (
                    <div key={i} className="rounded-lg border border-line bg-white p-3 text-xs">
                      <p className="mb-1 font-semibold">{algorithmMeta[r.algorithm].label}{r.iterations !== undefined && ` · k=${r.iterations}`}</p>
                      <p className="text-muted">{r.validSchedules} valid · {r.executionMs.toFixed(2)} ms · {fmt(r.effort)} {r.effortUnit}</p>
                    </div>
                  ))}
                </div>
                {selected.results.length > 9 && <p className="mt-2 text-xs text-muted">Showing 9 of {selected.results.length} results. Export for the full record.</p>}
              </div>
            )}
          </Card>

          <Card>
            <CardHeader title="Detailed experiment records" subtitle={`${records.length} result row${records.length === 1 ? '' : 's'} · units are per algorithm`} />
            <div className="max-h-[420px] overflow-auto">
              <table className="w-full min-w-[820px] text-left text-sm">
                <thead className="sticky top-0 bg-surface text-xs text-muted"><tr>{['Experiment', 'Algorithm', 'Valid', 'Time (ms)', 'Effort', 'Unit', 'Success prob.', 'Iter.'].map((h) => <th key={h} className="px-4 py-2.5 font-medium">{h}</th>)}</tr></thead>
                <tbody>
                  {(showAll ? records : records.slice(0, 30)).map((r, i) => (
                    <tr key={i} className="border-t border-line">
                      <td className="px-4 py-2.5 font-mono text-xs">{r.experiment_id}</td>
                      <td className="px-4 py-2.5">{algorithmMeta[r.algorithm].label}</td>
                      <td className="px-4 py-2.5">{r.valid_schedules}</td>
                      <td className="px-4 py-2.5">{r.execution_ms}</td>
                      <td className="px-4 py-2.5">{fmt(r.effort)}</td>
                      <td className="px-4 py-2.5 text-muted">{r.effort_unit}</td>
                      <td className="px-4 py-2.5">{r.success_probability === '' ? '—' : `${(Number(r.success_probability) * 100).toFixed(1)}%`}</td>
                      <td className="px-4 py-2.5">{r.iterations === '' ? '—' : r.iterations}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {records.length > 30 && <div className="border-t border-line p-3 text-center"><button className="text-sm text-primary hover:underline" onClick={() => setShowAll(!showAll)}>{showAll ? 'Show fewer' : `Show all ${records.length} rows`}</button></div>}
          </Card>
        </div>
      )}

      {confirmClear && (
        <Modal title="Clear recorded runs" onClose={() => setConfirmClear(false)} footer={<><Button onClick={() => setConfirmClear(false)}>Cancel</Button><Button variant="danger" onClick={() => { clear(); setConfirmClear(false); setSelId(null); toast.success('Recorded runs cleared') }}>Clear</Button></>}>
          <p className="text-sm">This permanently removes {recordedCount} recorded experiment{recordedCount === 1 ? '' : 's'} from this browser. Demonstration records are unaffected.</p>
        </Modal>
      )}
    </>
  )
}
