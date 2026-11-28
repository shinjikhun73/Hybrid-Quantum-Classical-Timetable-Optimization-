import { Card, CardHeader } from '@/components/shared/Card'
import { Badge } from '@/components/shared/Badge'
import { algorithmMeta } from '@/lib/algorithms'
import { fmt } from '@/lib/utils'
import type { Experiment } from '@/types'

export default function AlgorithmSummary({ experiment }: { experiment: Experiment }) {
  return (
    <Card>
      <CardHeader title="Algorithm execution summary" subtitle="Effort is counted in different units per algorithm and is not directly comparable." action={<Badge tone={experiment.origin === 'demo' ? 'demo' : 'actual'}>{experiment.origin === 'demo' ? 'Demonstration data' : 'Actual result'}</Badge>} />
      <div className="grid gap-3 p-5 sm:grid-cols-3">
        {experiment.results.map((r) => {
          const m = algorithmMeta[r.algorithm]
          return (
            <div key={r.algorithm} className="rounded-lg border border-line bg-surface p-4">
              <div className="mb-3 flex items-center gap-2 text-sm font-semibold">
                <span className="size-2.5 rounded-full" style={{ background: m.color }} />{m.label}
              </div>
              <dl className="space-y-1.5 text-xs">
                <Row k="Execution time" v={`${r.executionMs} ms`} />
                <Row k={m.effortLabel} v={fmt(r.effort)} />
                {r.iterations !== undefined && <Row k="Grover iterations" v={String(r.iterations)} />}
                {r.successProbability !== undefined && <Row k="Success probability" v={`${(r.successProbability * 100).toFixed(0)}%`} />}
              </dl>
            </div>
          )
        })}
      </div>
    </Card>
  )
}
const Row = ({ k, v }: { k: string; v: string }) => (
  <div className="flex justify-between gap-2"><dt className="text-muted">{k}</dt><dd className="font-medium">{v}</dd></div>
)
