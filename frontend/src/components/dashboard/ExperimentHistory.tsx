import { FlaskConical } from 'lucide-react'
import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import EmptyState from '@/components/shared/EmptyState'
import type { Experiment } from '@/types'

export default function ExperimentHistory({ experiments }: { experiments: Experiment[] }) {
  return (
    <Card>
      <CardHeader title="Recent experiment history" subtitle="Most recent first" />
      {experiments.length === 0 ? (
        <EmptyState icon={FlaskConical} title="No experiments yet" text="Run an algorithm from the Timetable Generator to record an experiment." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-muted">
              <tr className="border-b border-line">
                <th className="px-5 py-2.5 font-medium">ID</th>
                <th className="px-3 py-2.5 font-medium">Experiment</th>
                <th className="px-3 py-2.5 font-medium">Date</th>
                <th className="px-3 py-2.5 font-medium">Search space</th>
                <th className="px-5 py-2.5 font-medium">Source</th>
              </tr>
            </thead>
            <tbody>
              {experiments.map((e) => (
                <tr key={e.id} className="border-b border-line last:border-0 transition-colors hover:bg-surface">
                  <td className="px-5 py-3 font-mono text-xs">{e.id}</td>
                  <td className="px-3 py-3">{e.label}</td>
                  <td className="px-3 py-3 text-muted">{new Date(e.createdAt).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })}</td>
                  <td className="px-3 py-3">{e.searchSpace}</td>
                  <td className="px-5 py-3"><Badge tone={e.origin === 'demo' ? 'demo' : 'actual'}>{e.origin === 'demo' ? 'Demo' : 'Actual'}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}
