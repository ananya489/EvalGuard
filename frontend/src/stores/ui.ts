import { create } from 'zustand'
import { persist } from 'zustand/middleware'
export type Theme = 'dark' | 'light'
interface S { theme: Theme; setTheme: (t: Theme) => void; collapsed: boolean; toggleCollapsed: () => void; projectId: string; setProjectId: (id: string) => void }
export const useUi = create<S>()(persist((set) => ({
  theme: 'dark', setTheme: (theme) => set({ theme }),
  collapsed: false, toggleCollapsed: () => set((s) => ({ collapsed: !s.collapsed })),
  projectId: 'all', setProjectId: (projectId) => set({ projectId }),
}), { name: 'evalguard.ui' }))
