import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

const tones = {
  demo: 'bg-[#FFF6E5] text-[#9A6410] border-[#F6DFB2]',
  actual: 'bg-[#E7F7F0] text-[#0F7A4E] border-[#BDE8D4]',
  quantum: 'bg-[#F1EEFD] text-quantum border-[#DDD5FA]',
  neutral: 'bg-surface text-muted border-line',
  primary: 'bg-primary-soft text-primary border-[#D6DEFB]',
}
export function Badge({ tone = 'neutral', children }: { tone?: keyof typeof tones; children: ReactNode }) {
  return <span className={cn('inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium', tones[tone])}>{children}</span>
}
