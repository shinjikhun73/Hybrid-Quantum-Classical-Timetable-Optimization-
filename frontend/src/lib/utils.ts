import clsx, { type ClassValue } from 'clsx'
export const cn = (...v: ClassValue[]) => clsx(v)
export const fmt = (n: number) => n.toLocaleString('en-US')
