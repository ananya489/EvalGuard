import { create } from 'zustand'
export interface Toast { id: number; title: string; tone: 'success' | 'error' | 'info' }
interface S { toasts: Toast[]; push: (title: string, tone?: Toast['tone']) => void; dismiss: (id: number) => void }
let n = 0
export const useToast = create<S>((set) => ({
  toasts: [],
  push: (title, tone = 'info') => {
    const id = ++n
    set((s) => ({ toasts: [...s.toasts, { id, title, tone }] }))
    setTimeout(() => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })), 4000)
  },
  dismiss: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}))
export const toast = {
  success: (t: string) => useToast.getState().push(t, 'success'),
  error: (t: string) => useToast.getState().push(t, 'error'),
  info: (t: string) => useToast.getState().push(t, 'info'),
}
