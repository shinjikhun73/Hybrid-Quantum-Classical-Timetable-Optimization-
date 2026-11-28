import type { ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

const variants = {
  primary: 'bg-primary text-white hover:bg-[#2850cc] disabled:bg-primary/40',
  secondary: 'border border-line bg-white text-ink hover:bg-surface disabled:text-muted/50',
  danger: 'bg-danger text-white hover:bg-[#c44545]',
  ghost: 'text-muted hover:bg-surface hover:text-ink',
}
export default function Button({ variant = 'secondary', className, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof variants }) {
  return <button {...p} className={cn('inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed', variants[variant], className)} />
}
