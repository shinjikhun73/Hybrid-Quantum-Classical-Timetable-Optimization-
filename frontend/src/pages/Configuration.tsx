import { useRef, useState, type ChangeEvent } from 'react'
import { Loader2, RotateCcw, Save, Upload } from 'lucide-react'
import { useMutation, useQuery } from '@tanstack/react-query'
import PageHeader from '@/components/shared/PageHeader'
import Button from '@/components/shared/Button'
import Modal from '@/components/shared/Modal'
import { Badge } from '@/components/shared/Badge'
import ConfigSummary from '@/components/configuration/ConfigSummary'
import ConstraintsTab from '@/components/configuration/ConstraintsTab'
import { ClassroomsTab, CoursesTab, LecturersTab, StudentGroupsTab, TimeSlotsTab } from '@/components/configuration/tabs'
import { getDataset, getDatasets, saveConfiguration, uploadCsvDataset } from '@/services/configurationService'
import { apiErrorMessage } from '@/services/schedulingService'
import { qubitsNeeded } from '@/lib/problemSize'
import { useConfigurationStore } from '@/stores/configurationStore'
import { toast } from '@/stores/toastStore'
import { cn } from '@/lib/utils'

const TABS = [
  { id: 'courses', label: 'Courses', count: (c: ReturnType<typeof useConfigurationStore.getState>['config']) => c.courses.length },
  { id: 'studentGroups', label: 'Student groups', count: (c: ReturnType<typeof useConfigurationStore.getState>['config']) => c.studentGroups?.length ?? 0 },
  { id: 'lecturers', label: 'Lecturers', count: (c: ReturnType<typeof useConfigurationStore.getState>['config']) => c.lecturers.length },
  { id: 'classrooms', label: 'Classrooms', count: (c: ReturnType<typeof useConfigurationStore.getState>['config']) => c.classrooms.length },
  { id: 'slots', label: 'Time Slots', count: (c: ReturnType<typeof useConfigurationStore.getState>['config']) => c.timeSlots.length },
  { id: 'constraints', label: 'Constraints', count: (c: ReturnType<typeof useConfigurationStore.getState>['config']) => c.constraints.filter((x) => x.enabled).length },
] as const
type TabId = (typeof TABS)[number]['id']

export default function Configuration() {
  const { config, dirty, hydrate, reset, markSaved } = useConfigurationStore()
  const [tab, setTab] = useState<TabId>('courses')
  const [confirmReset, setConfirmReset] = useState(false)
  const datasets = useQuery({ queryKey: ['datasets'], queryFn: getDatasets })
  const loadDataset = useMutation({
    mutationFn: getDataset,
    onSuccess: (cfg, id) => {
      hydrate(cfg)
      const d = datasets.data?.find((x) => x.id === id)
      toast.success(`Loaded ${d?.name ?? id}${d ? ` (${d.qubits} qubits)` : ''}`)
    },
    onError: () => toast.error('Could not load that dataset. Check the backend connection.'),
  })
  const csvInput = useRef<HTMLInputElement>(null)
  const uploadCsv = useMutation({
    mutationFn: async (file: File) => uploadCsvDataset(await file.text()),
    onSuccess: (cfg, file) => {
      hydrate(cfg)
      toast.success(`Loaded ${file.name}: ${cfg.courses.length} courses, ${cfg.timeSlots.length} slots (${qubitsNeeded(cfg)} qubits)`)
    },
    onError: (e) => toast.error(apiErrorMessage(e, 'Could not read that CSV file.')),
  })
  /** Upload the chosen file, then clear the input so the same file can be chosen again. */
  const onCsvChosen = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) uploadCsv.mutate(file)
    e.target.value = ''
  }
  const save = useMutation({
    mutationFn: () => saveConfiguration(config),
    onSuccess: () => { markSaved(); toast.success('Configuration saved') },
    onError: () => toast.error('Could not save configuration. Check the backend connection.'),
  })

  return (
    <>
      <PageHeader title="Problem Configuration" description="Define courses, student groups, lecturers, classrooms, time slots and constraints. Changes apply immediately to every page; save to mark a checkpoint."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={dirty ? 'demo' : 'actual'}>{dirty ? 'Unsaved changes' : 'Saved'}</Badge>
            {/* Always shown, so a slow or failed list request does not make the dataset picker disappear. */}
            <select aria-label="Load dataset" value="" disabled={!datasets.data || loadDataset.isPending}
              onChange={(e) => e.target.value && loadDataset.mutate(e.target.value)}
              className="rounded-lg border border-line bg-white px-3 py-2 text-sm">
              <option value="">{datasets.data ? 'Load dataset…' : datasets.isError ? 'Datasets unavailable' : 'Loading datasets…'}</option>
              {datasets.data?.map((d) => <option key={d.id} value={d.id}>{d.name} · {d.qubits} qubits</option>)}
            </select>
            {datasets.isError && !datasets.data && (
              <Button disabled={datasets.isFetching} onClick={() => datasets.refetch()}>
                {datasets.isFetching ? <Loader2 className="size-4 animate-spin" /> : <RotateCcw className="size-4" />}Retry datasets
              </Button>
            )}
            <input ref={csvInput} type="file" accept=".csv,text/csv" className="hidden" onChange={onCsvChosen} />
            <Button disabled={uploadCsv.isPending} onClick={() => csvInput.current?.click()}
              title="One row per course. Header: course,lecturer,room,slots,student_groups. Separate several slots or groups with ;">
              {uploadCsv.isPending ? <Loader2 className="size-4 animate-spin" /> : <Upload className="size-4" />}Upload CSV
            </Button>
            <Button onClick={() => setConfirmReset(true)}><RotateCcw className="size-4" />Reset</Button>
            <Button variant="primary" disabled={!dirty || save.isPending} onClick={() => save.mutate()}>
              {save.isPending ? <Loader2 className="size-4 animate-spin" /> : <Save className="size-4" />}Save configuration
            </Button>
          </div>
        } />

      <div className="grid gap-6 xl:grid-cols-[1fr_320px]">
        <section className="min-w-0">
          <div role="tablist" className="mb-4 flex gap-1 overflow-x-auto rounded-xl border border-line bg-white p-1">
            {TABS.map((t) => (
              <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)}
                className={cn('flex items-center gap-2 whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors', tab === t.id ? 'bg-primary text-white' : 'text-muted hover:bg-surface hover:text-ink')}>
                {t.label}
                <span className={cn('rounded-full px-1.5 text-[11px]', tab === t.id ? 'bg-white/20' : 'bg-surface')}>{t.count(config)}</span>
              </button>
            ))}
          </div>
          {tab === 'courses' && <CoursesTab />}
          {tab === 'studentGroups' && <StudentGroupsTab />}
          {tab === 'lecturers' && <LecturersTab />}
          {tab === 'classrooms' && <ClassroomsTab />}
          {tab === 'slots' && <TimeSlotsTab />}
          {tab === 'constraints' && <ConstraintsTab />}
        </section>
        <ConfigSummary />
      </div>

      {confirmReset && (
        <Modal title="Reset configuration" onClose={() => setConfirmReset(false)}
          footer={<><Button onClick={() => setConfirmReset(false)}>Cancel</Button>
            <Button variant="danger" onClick={() => { reset(); toast.success('Configuration cleared'); setConfirmReset(false) }}>Reset</Button></>}>
          <p className="text-sm">This removes all courses, student groups, lecturers, classrooms and time slots from the working configuration.</p>
        </Modal>
      )}
    </>
  )
}
