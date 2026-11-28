import { create } from 'zustand'

export interface Toast { id: number; tone: 'success' | 'error' | 'info'; text: string }
interface ToastState { toasts: Toast[]; push: (tone: Toast['tone'], text: string) => void; dismiss: (id: number) => void }
let next = 1
export const useToastStore = create<ToastState>((set, get) => ({
  toasts: [],
  push: (tone, text) => {
    const id = next++
    set((s) => ({ toasts: [...s.toasts, { id, tone, text }] }))
    setTimeout(() => get().dismiss(id), 4000)
  },
  dismiss: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}))
export const toast = {
  success: (t: string) => useToastStore.getState().push('success', t),
  error: (t: string) => useToastStore.getState().push('error', t),
  info: (t: string) => useToastStore.getState().push('info', t),
}
