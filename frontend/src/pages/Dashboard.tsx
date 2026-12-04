import { BookOpen, CalendarClock, CheckCircle2, DoorOpen, Layers, Users, UsersRound, Info } from 'lucide-react'
import PageHeader from '@/components/shared/PageHeader'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { isSimulatedAlgorithm } from '@/lib/algorithms'
import KpiCard from '@/components/dashboard/KpiCard'
import AlgorithmSummary from '@/components/dashboard/AlgorithmSummary'
import ExperimentHistory from '@/components/dashboard/ExperimentHistory'
import ConfigStatus from '@/components/dashboard/ConfigStatus'
import ExecutionTimeChart from '@/components/charts/ExecutionTimeChart'
import { searchSpaceSize } from '@/lib/problemSize'
import { fmt } from '@/lib/utils'
import { useAllExperiments } from '@/hooks/useAllExperiments'
import { useValidScheduleCount } from '@/hooks/useValidScheduleCount'
import { useConfigurationStore } from '@/stores/configurationStore'

export default function Dashboard() {
  const { config } = useConfigurationStore()
  const { experiments } = useAllExperiments()
  const space = searchSpaceSize(config)
  const validCount = useValidScheduleCount(config)
  const latest = experiments[0]

  return (
    <>
      <PageHeader title="Dashboard" description="Overview of the timetable problem, search space and the latest classical and quantum experiments." />

      <div className="mb-6 flex items-start gap-3 rounded-xl border border-[#F6DFB2] bg-[#FFF9EC] px-4 py-3 text-sm text-[#7A5210]">
        <Info className="mt-0.5 size-4 shrink-0" />
        <p>The configuration, the experiment history and every count on this page come from the FastAPI backend. Quantum run times are simulator times.</p>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4 xl:grid-cols-7">
        <KpiCard label="Total Courses" value={config.courses.length} icon={BookOpen} />
        <KpiCard label="Student Groups" value={config.studentGroups?.length ?? 0} icon={UsersRound} />
        <KpiCard label="Total Lecturers" value={config.lecturers.length} icon={Users} />
        <KpiCard label="Classrooms" value={config.classrooms.length} icon={DoorOpen} />
        <KpiCard label="Time Slots" value={config.timeSlots.length} icon={CalendarClock} />
        <KpiCard label="Search Space" value={fmt(space)} hint={`${config.timeSlots.length}^${config.courses.length} schedules`} icon={Layers} accent="text-quantum bg-[#F1EEFD]" />
        <KpiCard label="Valid Schedules" value={validCount.value === null ? '—' : fmt(validCount.value)}
          hint={validCount.error ?? (validCount.value === null ? 'Counted by the backend on request' : 'Backend brute-force count')}
          icon={CheckCircle2} accent="text-success bg-[#E7F7F0]"
          action={<button type="button" disabled={validCount.running} onClick={validCount.count} className="text-[11px] font-medium text-primary hover:underline disabled:text-muted">
            {validCount.running ? 'Counting…' : validCount.value === null ? 'Count with backend' : 'Recount'}
          </button>} />
      </div>

      {latest ? (
        <div className="mt-6 grid gap-6 lg:grid-cols-3">
          <div className="space-y-6 lg:col-span-2">
            <AlgorithmSummary experiment={latest} />
            <Card>
              <CardHeader title="Algorithm comparison" subtitle={`Execution time${latest.results.some((r) => isSimulatedAlgorithm(r.algorithm)) ? ' · quantum results simulated' : ''} · ${latest.id} · ${latest.label}`} action={<Badge tone="actual">Backend result</Badge>} />
              <div className="p-5"><ExecutionTimeChart experiment={latest} /></div>
            </Card>
            <ExperimentHistory experiments={experiments} />
          </div>
          <div className="space-y-6">
            <ConfigStatus />
            <Card>
              <CardHeader title="Latest experiment" />
              <div className="space-y-2 p-5 text-sm">
                <p className="font-semibold">{latest.label}</p>
                <p className="font-mono text-xs text-muted">{latest.id}</p>
                <p className="text-xs text-muted">{new Date(latest.createdAt).toLocaleString('en-GB')}</p>
                <div className="flex gap-2 pt-1">
                  <Badge tone="quantum">{latest.courses} courses</Badge>
                  <Badge tone="neutral">{latest.slots} slots</Badge>
                  <Badge tone="neutral">{latest.searchSpace} states</Badge>
                </div>
              </div>
            </Card>
          </div>
        </div>
      ) : (
        <div className="mt-6"><ExperimentHistory experiments={[]} /></div>
      )}
    </>
  )
}
