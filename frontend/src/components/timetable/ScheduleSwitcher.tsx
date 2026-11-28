import { ChevronLeft, ChevronRight } from 'lucide-react'
import Button from '@/components/shared/Button'
import { Badge } from '@/components/shared/Badge'
import type { Timetable } from '@/types'

export default function ScheduleSwitcher({ list, index, onChange }: { list: Timetable[]; index: number; onChange: (i: number) => void }) {
  const t = list[index]
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button aria-label="Previous schedule" disabled={index === 0} onClick={() => onChange(index - 1)} className="px-2"><ChevronLeft className="size-4" /></Button>
      <select aria-label="Select schedule" value={index} onChange={(e) => onChange(Number(e.target.value))} className="rounded-lg border border-line bg-white px-3 py-2 text-sm outline-none focus:border-primary">
        {list.map((x, i) => <option key={x.id} value={i}>Schedule {i + 1} of {list.length} · {x.id}</option>)}
      </select>
      <Button aria-label="Next schedule" disabled={index === list.length - 1} onClick={() => onChange(index + 1)} className="px-2"><ChevronRight className="size-4" /></Button>
      {t?.count !== undefined && <Badge tone="quantum">Measured {t.count}×</Badge>}
    </div>
  )
}
