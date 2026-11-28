import { CheckCircle2, CircleAlert, Info, X } from 'lucide-react'
import { useToastStore } from '@/stores/toastStore'

const tone = { success: [CheckCircle2, 'text-success'], error: [CircleAlert, 'text-danger'], info: [Info, 'text-primary'] } as const
export default function Toaster() {
  const { toasts, dismiss } = useToastStore()
  return (
    <div className="fixed bottom-4 right-4 z-[60] flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2" aria-live="polite">
      {toasts.map((t) => {
        const [Icon, color] = tone[t.tone]
        return (
          <div key={t.id} className="flex items-start gap-3 rounded-xl border border-line bg-white p-3 text-sm shadow-lg">
            <Icon className={`mt-0.5 size-4 shrink-0 ${color}`} />
            <p className="flex-1">{t.text}</p>
            <button aria-label="Dismiss" onClick={() => dismiss(t.id)} className="text-muted hover:text-ink"><X className="size-4" /></button>
          </div>
        )
      })}
    </div>
  )
}
