import { z } from 'zod'
export const gateSchema = z.object({ name: z.string().trim().min(2, 'Name is required').max(80), projectId: z.string().min(1, 'Select a project'), metric: z.enum(['correctness_min', 'pass_rate_min', 'correctness_drop_max', 'latency_max_ms', 'error_rate_max', 'cost_max_usd']), threshold: z.number({ invalid_type_error: 'Enter a number' }).min(0, 'Must be 0 or more'), enabled: z.boolean() })
export type GateForm = z.infer<typeof gateSchema>
/** percent=true: user types a percentage; stored as a fraction. */
export const GATE_META: Record<GateForm['metric'], { label: string; unit: string; percent: boolean }> = {
  correctness_min: { label: 'Minimum correctness', unit: '%', percent: true }, pass_rate_min: { label: 'Minimum pass rate', unit: '%', percent: true },
  correctness_drop_max: { label: 'Maximum correctness regression', unit: 'pp', percent: false }, latency_max_ms: { label: 'Maximum average latency', unit: 'ms', percent: false },
  error_rate_max: { label: 'Maximum error rate', unit: '%', percent: true }, cost_max_usd: { label: 'Maximum estimated evaluation cost', unit: 'USD', percent: false },
}
export const showThreshold = (m: GateForm['metric'], v: number) => (GATE_META[m].percent ? `${+(v * 100).toFixed(2)}%` : `${v} ${GATE_META[m].unit}`)
