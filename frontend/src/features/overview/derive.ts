import type { Experiment, ModelConfig } from '@/types'
export const shortName = (n: string) => n.split(' (')[0]
export const finished = (e: Experiment) => !!e.summary && (e.status === 'completed' || e.status === 'partially_completed')
export function modelAgg(exps: Experiment[], models: ModelConfig[]) {
  const m = new Map<string, { n: number; corr: number; lat: number; pass: number; tokens: number; cost: number }>()
  for (const e of exps.filter(finished)) for (const s of e.summary!.byModel) {
    const a = m.get(s.modelId) ?? { n: 0, corr: 0, lat: 0, pass: 0, tokens: 0, cost: 0 }
    a.n += s.n; a.corr += s.correctness * s.n; a.lat += s.avgLatencyMs * s.n; a.pass += s.passRate * s.n; a.tokens += s.tokens; a.cost += s.costUsd
    m.set(s.modelId, a)
  }
  return [...m.entries()].map(([id, a]) => ({ id, name: shortName(models.find((x) => x.id === id)?.displayName ?? id), correctness: a.corr / a.n, latencyMs: a.lat / a.n, passRate: a.pass / a.n, tokens: a.tokens, costUsd: a.cost }))
}
