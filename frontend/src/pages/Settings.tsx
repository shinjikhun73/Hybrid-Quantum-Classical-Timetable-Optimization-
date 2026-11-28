import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Loader2, Plug, RotateCcw, Trash2 } from 'lucide-react'
import PageHeader from '@/components/shared/PageHeader'
import { Card, CardHeader } from '@/components/shared/Card'
import Button from '@/components/shared/Button'
import Modal from '@/components/shared/Modal'
import { Badge } from '@/components/shared/Badge'
import { API_BASE_URL, USE_MOCK } from '@/services/api'
import { getHealth } from '@/services/configurationService'
import { simulators } from '@/lib/simulators'
import { cn } from '@/lib/utils'
import { useGeneratorStore } from '@/stores/generatorStore'
import { useSettingsStore } from '@/stores/settingsStore'
import { useUiStore } from '@/stores/uiStore'
import { toast } from '@/stores/toastStore'

const field = 'mt-1 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm font-normal outline-none focus:border-primary focus:ring-2 focus:ring-primary/20'
const TEAM = ['Kong Visal', 'Hong Layeang', 'Eang Haysan', 'Soun Sokhunmony']

export default function Settings() {
  const s = useSettingsStore()
  const g = useGeneratorStore()
  const { collapsed, toggleCollapsed } = useUiStore()
  const [confirm, setConfirm] = useState(false)
  const [name, setName] = useState(s.projectName)
  const nameError = !name.trim() ? 'Project name is required' : name.length > 60 ? 'Maximum 60 characters' : ''
  const test = useMutation({
    mutationFn: getHealth,
    onSuccess: (h) => toast.success(h.mode === 'mock' ? 'Mock-data mode is active. No backend request was made.' : 'Backend is reachable.'),
    onError: () => toast.error(`Could not reach ${API_BASE_URL}/api/health`),
  })
  const defaultSim = s.defaultSimulator || (USE_MOCK ? 'local' : 'aer_simulator')

  return (
    <>
      <PageHeader title="Settings" description="Application preferences, defaults for new runs, simulator configuration and project information."
        action={<Button onClick={() => { s.reset(); setName('Timetable Optimization · Group 04'); toast.success('Settings reset to defaults') }}><RotateCcw className="size-4" />Reset settings</Button>} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Application" />
          <div className="space-y-4 p-5">
            <form onSubmit={(e) => { e.preventDefault(); if (!nameError) { s.update({ projectName: name.trim() }); toast.success('Project name saved') } }}>
              <label className="block text-xs font-medium" htmlFor="pname">Project name</label>
              <div className="flex gap-2">
                <input id="pname" value={name} onChange={(e) => setName(e.target.value)} className={cn(field, nameError && 'border-danger')} />
                <Button variant="primary" type="submit" className="mt-1" disabled={!!nameError || name.trim() === s.projectName}>Save</Button>
              </div>
              {nameError && <p className="mt-1 text-xs text-danger">{nameError}</p>}
            </form>
            <div>
              <p className="text-xs font-medium">Theme</p>
              <div className="mt-1 inline-flex rounded-lg border border-line p-1 text-sm">
                <button className="rounded-md bg-primary px-3 py-1.5 font-medium text-white" aria-pressed>Light</button>
                <button disabled title="Not available yet" className="rounded-md px-3 py-1.5 text-muted/60">Dark</button>
                <button disabled title="Not available yet" className="rounded-md px-3 py-1.5 text-muted/60">System</button>
              </div>
              <p className="mt-1 text-[11px] text-muted">Only the light theme is available in this version.</p>
            </div>
            <label className="flex items-center justify-between text-sm">
              <span>Collapse sidebar<span className="block text-xs text-muted">Applies to desktop screens</span></span>
              <input type="checkbox" checked={collapsed} onChange={toggleCollapsed} className="size-4 accent-primary" />
            </label>
          </div>
        </Card>

        <Card>
          <CardHeader title="Defaults for new runs" subtitle="Also applied to the current session" />
          <div className="space-y-4 p-5">
            <label className="block text-xs font-medium">Default algorithm
              <select className={field} value={s.defaultAlgorithm} onChange={(e) => { const v = e.target.value as typeof s.defaultAlgorithm; s.update({ defaultAlgorithm: v }); g.setAlgorithm(v); toast.success('Default algorithm updated') }}>
                <option value="brute-force">Brute Force</option><option value="backtracking">Backtracking</option><option value="grover">Grover's Algorithm</option><option value="all">Compare All</option>
              </select>
            </label>
            <label className="block text-xs font-medium">Default measurement shots
              <select className={field} value={s.defaultShots} onChange={(e) => { const v = Number(e.target.value); s.update({ defaultShots: v }); g.setShots(v); toast.success('Default shots updated') }}>
                {[256, 512, 1024, 2048, 4096, 8192].map((n) => <option key={n}>{n}</option>)}
              </select>
            </label>
          </div>
        </Card>

        <Card>
          <CardHeader title="Quantum simulator" action={<Badge tone={USE_MOCK ? 'demo' : 'actual'}>{USE_MOCK ? 'Mock-data mode' : 'Backend mode'}</Badge>} />
          <div className="space-y-4 p-5">
            <label className="block text-xs font-medium">Default simulator
              <select className={field} value={defaultSim} onChange={(e) => { s.update({ defaultSimulator: e.target.value }); g.setSimulator(e.target.value); toast.success('Default simulator updated') }}>
                {simulators.map((o) => <option key={o.id} value={o.id} disabled={USE_MOCK && o.needsBackend}>{o.label}{USE_MOCK && o.needsBackend ? ' (needs backend)' : ''}</option>)}
              </select>
            </label>
            <dl className="space-y-2 text-sm">
              <div className="flex justify-between gap-3"><dt className="text-muted">API base URL</dt><dd className="truncate font-mono text-xs">{API_BASE_URL}</dd></div>
              <div className="flex justify-between"><dt className="text-muted">Data mode</dt><dd className="font-medium">{USE_MOCK ? 'Mock data' : 'FastAPI backend'}</dd></div>
            </dl>
            <p className="text-xs text-muted">The API URL and mock mode come from <span className="font-mono">VITE_API_BASE_URL</span> and <span className="font-mono">VITE_USE_MOCK</span> in <span className="font-mono">.env</span>.</p>
            <Button disabled={test.isPending} onClick={() => test.mutate()}>{test.isPending ? <Loader2 className="size-4 animate-spin" /> : <Plug className="size-4" />}Test connection</Button>
          </div>
        </Card>

        <Card>
          <CardHeader title="Project information" />
          <div className="space-y-4 p-5 text-sm">
            <div><p className="text-xs text-muted">Title</p><p className="font-medium">Hybrid Quantum-Classical Timetable Optimization</p></div>
            <div><p className="text-xs text-muted">Course</p><p className="font-medium">Quantum Computing · Group 04, Team 05</p></div>
            <div><p className="text-xs text-muted">Supervising lecturer</p><p className="font-medium">Ms. HENG Sovanmonynuth</p></div>
            <div>
              <p className="mb-2 text-xs text-muted">Team</p>
              <ul className="grid grid-cols-2 gap-2">{TEAM.map((m) => <li key={m} className="flex items-center gap-2"><span className="grid size-7 place-items-center rounded-full bg-primary-soft text-[11px] font-semibold text-primary">{m.split(' ').map((p) => p[0]).join('')}</span>{m}</li>)}</ul>
            </div>
          </div>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader title="Saved data" subtitle="Configuration, experiments and settings are stored in this browser only." />
        <div className="p-5"><Button variant="danger" onClick={() => setConfirm(true)}><Trash2 className="size-4" />Erase all saved data</Button></div>
      </Card>
      {confirm && (
        <Modal title="Erase all saved data" onClose={() => setConfirm(false)} footer={<><Button onClick={() => setConfirm(false)}>Cancel</Button>
          <Button variant="danger" onClick={() => { Object.keys(localStorage).filter((k) => k.startsWith('quantum-scheduler-')).forEach((k) => localStorage.removeItem(k)); location.reload() }}>Erase and reload</Button></>}>
          <p className="text-sm">This removes your problem configuration, recorded experiments and settings, then reloads the app with the sample dataset.</p>
        </Modal>
      )}
    </>
  )
}
