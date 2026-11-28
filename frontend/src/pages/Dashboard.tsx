import { useMemo } from 'react'
import { BookOpen, CalendarClock, CheckCircle2, DoorOpen, Layers, Users, Info } from 'lucide-react'
import PageHeader from '@/components/shared/PageHeader'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import KpiCard from '@/components/dashboard/KpiCard'
import AlgorithmSummary from '@/components/dashboard/AlgorithmSummary'
import ExperimentHistory from '@/components/dashboard/ExperimentHistory'
import ConfigStatus from '@/components/dashboard/ConfigStatus'
import ExecutionTimeChart from '@/components/charts/ExecutionTimeChart'
import { countValidSchedules, searchSpaceSize } from '@/lib/scheduling'
import { fmt } from '@/lib/utils'
import { useAllExperiments } from '@/hooks/useAllExperiments'
import { useConfigurationStore } from '@/stores/configurationStore'

export default function Dashboard() {
  const { config } = useConfigurationStore()
  const { experiments } = useAllExperiments()
  const space = searchSpaceSize(config)
  // Exhaustive local enumeration, only for small spaces.
  const valid = useMemo(() => (space <= 100_000 ? countValidSchedules(config) : null), [config, space])
  const latest = experiments[0]

  return (
    <>
      <PageHeader title="Dashboard" description="Overview of the timetable problem, search space and the latest classical and quantum experiments." />

      <div className="mb-6 flex items-start gap-3 rounded-xl border border-[#F6DFB2] bg-[#FFF9EC] px-4 py-3 text-sm text-[#7A5210]">
        <Info className="mt-0.5 size-4 shrink-0" />
        <p>Mock-data mode: the dataset and experiment history below are demonstration data. Configuration counts and the valid-schedule total are computed locally from the current configuration; no solver or quantum simulation has been run.</p>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-6">
        <KpiCard label="Total Courses" value={config.courses.length} icon={BookOpen} />
        <KpiCard label="Total Lecturers" value={config.lecturers.length} icon={Users} />
        <KpiCard label="Classrooms" value={config.classrooms.length} icon={DoorOpen} />
        <KpiCard label="Time Slots" value={config.timeSlots.length} icon={CalendarClock} />
        <KpiCard label="Search Space" value={fmt(space)} hint={`${config.timeSlots.length}^${config.courses.length} schedules`} icon={Layers} accent="text-quantum bg-[#F1EEFD]" />
        <KpiCard label="Valid Schedules" value={valid === null ? 'n/a' : fmt(valid)} hint="Enumerated locally" icon={CheckCircle2} accent="text-success bg-[#E7F7F0]" />
      </div>

      {latest ? (
        <div className="mt-6 grid gap-6 lg:grid-cols-3">
          <div className="space-y-6 lg:col-span-2">
            <AlgorithmSummary experiment={latest} />
            <Card>
              <CardHeader title="Algorithm comparison" subtitle={`Execution time · ${latest.id} · ${latest.label}`} action={<Badge tone={latest.origin === 'demo' ? 'demo' : 'actual'}>{latest.origin === 'demo' ? 'Demonstration data' : 'Actual result'}</Badge>} />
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
