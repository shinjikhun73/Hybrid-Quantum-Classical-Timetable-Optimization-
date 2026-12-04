import { useState } from 'react'
import { AlertTriangle, CalendarX, CircleAlert, Loader2, Play, RotateCcw } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import PageHeader from '@/components/shared/PageHeader'
import { Card, CardHeader } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import { Badge } from '@/components/shared/Badge'
import EmptyState from '@/components/shared/EmptyState'
import AlgorithmSelector from '@/components/timetable/AlgorithmSelector'
import RunMetrics from '@/components/timetable/RunMetrics'
import TimetableGrid from '@/components/timetable/TimetableGrid'
import ScheduleSwitcher from '@/components/timetable/ScheduleSwitcher'
import ScheduleDetails from '@/components/timetable/ScheduleDetails'
import ValidationPanel from '@/components/timetable/ValidationPanel'
import ManualCheck from '@/components/timetable/ManualCheck'
import { algorithmMeta } from '@/lib/algorithms'
import { configurationIssues } from '@/lib/validation'
import { cn } from '@/lib/utils'
import { apiErrorMessage, generateAvailable, runBlocker } from '@/services/schedulingService'
import { useConfigurationStore } from '@/stores/configurationStore'
import { useGeneratorStore } from '@/stores/generatorStore'
import { toast } from '@/stores/toastStore'
import { useExperimentStore } from '@/stores/experimentStore'
import type { AlgorithmKey } from '@/types'

const ORDER: AlgorithmKey[] = ['brute-force', 'backtracking', 'branch-and-bound', 'grover', 'gas', 'qaoa']

export default function TimetableGenerator() {
  const config = useConfigurationStore((s) => s.config)
  const g = useGeneratorStore()
  const [roundsWithoutImprovement, setRoundsWithoutImprovement] = useState(6)
  const [layers, setLayers] = useState(1)
  const [seed, setSeed] = useState('')
  const gasBlocker = runBlocker('gas', config)
  const keys: AlgorithmKey[] = g.algorithm === 'all'
    ? ORDER.filter((k) => !(gasBlocker && k === 'gas'))
    : [g.algorithm]
  const errors = configurationIssues(config).filter((i) => i.level === 'error')
  const blockers = keys.map((k) => ({ k, why: runBlocker(k, config) })).filter((b) => b.why)

  const record = useExperimentStore((s) => s.record)
  const run = useMutation({
    mutationFn: () => generateAvailable(keys, config, {
      iterations: g.iterations,
      shots: g.shots,
      roundsWithoutImprovement,
      layers,
      seed: seed === '' ? undefined : Math.max(0, Math.floor(Number(seed))),
    }),
    onSuccess: ({ runs, skipped }) => {
      toast.success(`Finished: ${runs.map((r) => `${algorithmMeta[r.algorithm].label} found ${r.totalValid}`).join(' · ')}`)
      if (skipped.length) toast.info(`${skipped.map((k) => algorithmMeta[k].label).join(', ')} not available on the backend yet; skipped.`)
    },
    onError: (e) => toast.error(apiErrorMessage(e, 'Generation failed. Check the configuration or backend connection.')),
  })
  const doRun = () => run.mutate(undefined, { onSuccess: ({ runs }) => { g.setRuns(runs); record(config, runs, runs.length > 1 ? 'Generator · compare all' : `Generator · ${algorithmMeta[runs[0].algorithm].label}`) } })

  const activeRun = g.activeKey ? g.runs[g.activeKey] : undefined
  const list = activeRun?.timetables ?? []
  const index = Math.min(g.selected, Math.max(0, list.length - 1))
  const current = list[index]
  const stale = !!activeRun && activeRun.configSig !== JSON.stringify(config)
  const ran = ORDER.filter((k) => g.runs[k])
  const disabled = run.isPending || errors.length > 0 || blockers.length > 0
  const status = run.isPending ? { t: 'Running', tone: 'primary' as const } : run.isError ? { t: 'Failed', tone: 'demo' as const } : activeRun ? { t: 'Completed', tone: 'actual' as const } : { t: 'Idle', tone: 'neutral' as const }

  return (
    <>
      <PageHeader title="Timetable Generator" description="Choose a solver, compare its cost and effort, and inspect valid timetables against the constraints." />

      <Card className="mb-6">
        <CardHeader title="1 · Algorithm" subtitle="Each algorithm counts its effort in a different unit." action={<Badge tone={status.tone}>{status.t}</Badge>} />
        <div className="space-y-5 p-5">
          <AlgorithmSelector value={g.algorithm} onChange={g.setAlgorithm} disabled={run.isPending} />

          {(g.algorithm === 'grover' || g.algorithm === 'all') && (
            <div className="grid gap-4 rounded-lg border border-[#DDD5FA] bg-[#F9F8FE] p-4 sm:grid-cols-2">
              <label className="text-xs font-medium">Grover iterations
                <input type="number" min={0} max={64} placeholder="Auto (optimal)" value={g.iterations ?? ''} onChange={(e) => g.setIterations(e.target.value === '' ? null : Math.max(0, Math.min(64, Math.floor(Number(e.target.value)))))}
                  className="mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-quantum" />
              </label>
              <label className="text-xs font-medium">Measurement shots
                <select value={g.shots} onChange={(e) => g.setShots(Number(e.target.value))} className="mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-quantum">
                  {[256, 512, 1024, 2048, 4096].map((n) => <option key={n}>{n}</option>)}
                </select>
              </label>
            </div>
          )}

          {(g.algorithm === 'gas' || g.algorithm === 'qaoa' || g.algorithm === 'all') && (
            <div className="grid gap-4 rounded-lg border border-[#DDD5FA] bg-[#F9F8FE] p-4 sm:grid-cols-3">
              <label className="text-xs font-medium">Random seed (optional)
                <input type="number" min={0} step={1} value={seed} onChange={(e) => setSeed(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-quantum" />
              </label>
              {(g.algorithm === 'gas' || g.algorithm === 'all') && (
                <label className="text-xs font-medium">GAS rounds without improvement
                  <input type="number" min={1} max={100} step={1} value={roundsWithoutImprovement}
                    onChange={(e) => setRoundsWithoutImprovement(Math.max(1, Math.min(100, Math.floor(Number(e.target.value) || 1))))}
                    className="mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-quantum" />
                </label>
              )}
              {(g.algorithm === 'qaoa' || g.algorithm === 'all') && (
                <label className="text-xs font-medium">QAOA layers (1–3)
                  <input type="number" min={1} max={3} step={1} value={layers}
                    onChange={(e) => setLayers(Math.max(1, Math.min(3, Math.floor(Number(e.target.value) || 1))))}
                    className="mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-quantum" />
                </label>
              )}
            </div>
          )}

          {(errors.length > 0 || blockers.length > 0 || (g.algorithm === 'all' && gasBlocker)) && (
            <div className="flex gap-3 rounded-lg border border-[#F2C4C4] bg-[#FDF3F3] p-3 text-sm text-[#9B3030]">
              <CircleAlert className="mt-0.5 size-4 shrink-0" />
              <ul className="space-y-0.5">
                {errors.map((e) => <li key={e.text}>{e.text}</li>)}
                {blockers.map((b) => <li key={b.k}>{algorithmMeta[b.k].label}: {b.why}</li>)}
                {g.algorithm === 'all' && gasBlocker && <li>Grover Adaptive Search: {gasBlocker} It will be skipped in this comparison.</li>}
                {errors.length > 0 && <li className="text-xs">Fix these in Problem Configuration.</li>}
              </ul>
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            <Button variant="primary" disabled={disabled} onClick={doRun}>
              {run.isPending ? <Loader2 className="size-4 animate-spin" /> : <Play className="size-4" />}
              {run.isPending ? 'Generating…' : 'Generate timetables'}
            </Button>
            <Button disabled={run.isPending || ran.length === 0} onClick={() => { g.clear(); run.reset() }}><RotateCcw className="size-4" />Clear results</Button>
          </div>
        </div>
      </Card>

      {ran.length === 0 ? (
        <Card><EmptyState icon={CalendarX} title="No timetables generated yet" text="Select an algorithm and press Generate. Only schedules that pass every enabled constraint are listed." /></Card>
      ) : (
        <div className="space-y-6">
          {ran.length > 1 && (
            <div role="tablist" className="flex gap-1 overflow-x-auto rounded-xl border border-line bg-white p-1">
              {ran.map((k) => (
                <button key={k} role="tab" aria-selected={g.activeKey === k} onClick={() => g.setActive(k)}
                  className={cn('whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors', g.activeKey === k ? (k === 'grover' ? 'bg-quantum text-white' : 'bg-primary text-white') : 'text-muted hover:bg-surface')}>
                  {algorithmMeta[k].label} <span className="opacity-70">({g.runs[k]!.totalValid})</span>
                </button>
              ))}
            </div>
          )}
          {stale && (
            <div className="flex items-center gap-3 rounded-xl border border-[#F6DFB2] bg-[#FFF9EC] px-4 py-3 text-sm text-[#7A5210]">
              <AlertTriangle className="size-4 shrink-0" />The configuration changed after this run, so these results may be outdated. Generate again to refresh.
            </div>
          )}
          {activeRun && <RunMetrics run={activeRun} />}

          {!current ? (
            <Card><EmptyState icon={CalendarX} title="No valid schedule found" text={activeRun?.algorithm === 'grover' ? 'No measurement decoded to a valid schedule. Try more shots or a different iteration count; invalid measurements are never shown as solutions.' : 'No schedule satisfies every enabled constraint. Relax a constraint or widen availability in Problem Configuration.'} /></Card>
          ) : (
            <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
              <div className="min-w-0 space-y-6">
                <Card>
                  <CardHeader title="2 · Timetable" subtitle="Rows are time slots; columns are classrooms." action={<ScheduleSwitcher list={list} index={index} onChange={g.select} />} />
                  <div className="p-5"><TimetableGrid config={config} timetable={current} /></div>
                </Card>
                <ScheduleDetails config={config} timetable={current} all={list} />
              </div>
              <ValidationPanel config={config} timetable={current} />
            </div>
          )}
        </div>
      )}

      <div className="mt-6"><ManualCheck config={config} /></div>
    </>
  )
}
