import type { GateMetric, QualityGate } from "@/types"

export interface RunSummary { correctness: number; passRate: number; avgLatencyMs: number; errorRate: number; costUsd: number; baselineCorrectness?: number }
export interface GateResult { gate: QualityGate; passed: boolean; actual: number | null; reason: string }

export function evaluateGate(gate: QualityGate, run: RunSummary): GateResult {
  const pick: Record<GateMetric, number | null> = {
    correctness_min: run.correctness, pass_rate_min: run.passRate,
    correctness_drop_max: run.baselineCorrectness === undefined ? null : (run.baselineCorrectness - run.correctness) * 100,
    latency_max_ms: run.avgLatencyMs, error_rate_max: run.errorRate, cost_max_usd: run.costUsd,
  }
  const actual = pick[gate.metric]
  if (actual === null) return { gate, passed: false, actual, reason: "No baseline available to compute regression" }
  const isMin = gate.metric.endsWith("_min")
  const passed = isMin ? actual >= gate.threshold : actual <= gate.threshold
  return { gate, passed, actual, reason: `${actual.toFixed(3)} ${passed ? (isMin ? ">=" : "<=") : (isMin ? "<" : ">")} ${gate.threshold}` }
}
export const evaluateGates = (gates: QualityGate[], run: RunSummary) =>
  gates.filter((g) => g.enabled).map((g) => evaluateGate(g, run))
