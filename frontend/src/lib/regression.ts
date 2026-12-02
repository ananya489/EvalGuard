import type { MetricDelta } from "@/types"

/** Scores are fractions in [0,1]. Percentage-point delta is an absolute difference x100;
 *  relative % change is (candidate-baseline)/baseline x100. They are NOT interchangeable. */
export function computeDelta(metric: string, baseline: number, candidate: number): MetricDelta {
  const deltaPoints = round((candidate - baseline) * 100, 2)
  const deltaRelativePct = baseline === 0 ? 0 : round(((candidate - baseline) / baseline) * 100, 2)
  return { metric, baseline, candidate, deltaPoints, deltaRelativePct, severity: severity(deltaPoints) }
}
export function severity(deltaPoints: number): MetricDelta["severity"] {
  const drop = -deltaPoints
  if (drop <= 0) return "none"
  if (drop < 3) return "minor"
  if (drop < 10) return "major"
  return "critical"
}
export function round(n: number, d = 2): number { const f = 10 ** d; return Math.round(n * f) / f }
export const fmtPoints = (p: number) => `${p > 0 ? "+" : ""}${p.toFixed(1)} pp`
export const fmtPct = (f: number) => `${(f * 100).toFixed(1)}%`

export function diffCases(base: Record<string, boolean>, cand: Record<string, boolean>) {
  const newlyFailed: string[] = [], improved: string[] = []
  for (const id of Object.keys(base)) {
    if (!(id in cand)) continue
    if (base[id] && !cand[id]) newlyFailed.push(id)
    if (!base[id] && cand[id]) improved.push(id)
  }
  return { newlyFailed, improved }
}

import type { Baseline, Experiment } from '@/types'
export interface RegressionRow { baseline: Experiment; candidate: Experiment; deltaPoints: number; exceeds: boolean }
/** Candidates in the same project+dataset created after a project's baseline, with correctness change in percentage points. */
export function findRegressions(exps: Experiment[], baselines: Baseline[], maxDropPoints = 5): RegressionRow[] {
  return baselines.flatMap((b) => {
    const base = exps.find((e) => e.id === b.experimentId)
    if (!base?.summary) return []
    return exps.filter((e) => e.id !== base.id && e.projectId === base.projectId && e.datasetId === base.datasetId && e.status === 'completed' && e.summary && e.createdAt > base.createdAt)
      .map((candidate) => { const deltaPoints = (candidate.summary!.correctness - base.summary!.correctness) * 100; return { baseline: base, candidate, deltaPoints, exceeds: -deltaPoints > maxDropPoints } })
  })
}
