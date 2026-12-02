import { create } from 'zustand'
import { persist } from 'zustand/middleware'
/** Frontend-only preferences. Never holds credentials. */
export interface SettingsState { name: string; email: string; workspace: string; concurrency: number; maxRetries: number; timeoutSec: number; notifyFailures: boolean; notifyRegressions: boolean; notifyCompletion: boolean; exportFormat: 'csv' | 'json'; update: (p: Partial<Omit<SettingsState, 'update'>>) => void }
export const useSettings = create<SettingsState>()(persist((set) => ({ name: 'Ananya Rajput', email: 'ananyarajput@example.com', workspace: 'Acme AI Platform', concurrency: 4, maxRetries: 2, timeoutSec: 30, notifyFailures: true, notifyRegressions: true, notifyCompletion: false, exportFormat: 'csv', update: (p) => set(p) }), { name: 'evalguard.settings' }))
