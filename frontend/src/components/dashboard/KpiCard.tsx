import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import { Card } from '@/components/shared/Card'

export default function KpiCard({ label, value, hint, icon: Icon, accent = 'text-primary bg-primary-soft', action }: { label: string; value: string | number; hint?: string; icon: LucideIcon; accent?: string; action?: ReactNode }) {
  return (
    <Card className="p-4 transition-shadow hover:shadow-md">
      <div className={`mb-3 grid size-9 place-items-center rounded-lg ${accent}`}><Icon className="size-[18px]" /></div>
      <p className="text-2xl font-semibold tracking-tight">{value}</p>
      <p className="text-xs font-medium text-muted">{label}</p>
      {hint && <p className="mt-1 text-[11px] text-muted/80">{hint}</p>}
      {action && <div className="mt-2">{action}</div>}
    </Card>
  )
}
