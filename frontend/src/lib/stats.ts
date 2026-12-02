import type { EvaluationResult, ExperimentSummary, ModelConfig, ModelStats, TestCase } from '@/types'
import { DEFAULT_PROFILE, PROFILES } from '@/mocks/seed'

const mean = (a: number[]) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0)
export function percentile(a: number[], p: number): number {
  if (!a.length) return 0
  const s = [...a].sort((x, y) => x - y)
  return s[Math.min(s.length - 1, Math.ceil((p / 100) * s.length) - 1)]
}
const score = (r: EvaluationResult, m: string) => r.scores.find((s) => s.metric === m)?.value
const costPer1k = (models: ModelConfig[], id: string) => (PROFILES[id] ?? DEFAULT_PROFILE).costPer1k * (models.find((m) => m.id === id) ? 1 : 1)

export function statsForModel(results: EvaluationResult[], modelId: string, models: ModelConfig[]): ModelStats {
  const rs = results.filter((r) => r.modelId === modelId)
  const ok = rs.filter((r) => !r.error)
  const avg = (m: string) => mean(ok.map((r) => score(r, m)).filter((v): v is number => v !== undefined))
  const faith = ok.map((r) => score(r, 'faithfulness')).filter((v): v is number => v !== undefined)
  const tokens = rs.reduce((a, r) => a + r.tokens, 0)
  return {
    modelId, n: rs.length, correctness: avg('correctness'), relevance: avg('relevance'), completeness: avg('completeness'), semantic: avg('semantic_similarity'),
    faithfulness: faith.length ? mean(faith) : undefined, passRate: rs.length ? rs.filter((r) => r.passed).length / rs.length : 0,
    avgLatencyMs: mean(rs.map((r) => r.latencyMs)), p95LatencyMs: percentile(rs.map((r) => r.latencyMs), 95), tokens,
    costUsd: (tokens / 1000) * costPer1k(models, modelId), errorRate: rs.length ? rs.filter((r) => r.error).length / rs.length : 0,
  }
}
export function summarize(results: EvaluationResult[], modelIds: string[], models: ModelConfig[]): ExperimentSummary {
  const byModel = modelIds.map((id) => statsForModel(results, id, models)).filter((m) => m.n > 0)
  const ok = results.filter((r) => !r.error)
  return {
    responses: results.length, correctness: mean(ok.map((r) => score(r, 'correctness')).filter((v): v is number => v !== undefined)),
    passRate: results.length ? results.filter((r) => r.passed).length / results.length : 0, avgLatencyMs: mean(results.map((r) => r.latencyMs)),
    tokens: byModel.reduce((a, m) => a + m.tokens, 0), costUsd: byModel.reduce((a, m) => a + m.costUsd, 0), errorRate: results.length ? results.filter((r) => r.error).length / results.length : 0, byModel,
  }
}
export function categoryScores(results: EvaluationResult[], cases: TestCase[]) {
  const cat = new Map(cases.map((c) => [c.id, c.category ?? 'Uncategorised']))
  const acc = new Map<string, number[]>()
  for (const r of results) { if (r.error) continue; const k = `${r.modelId}|${cat.get(r.testCaseId) ?? 'Uncategorised'}`; const v = score(r, 'correctness'); if (v !== undefined) acc.set(k, [...(acc.get(k) ?? []), v]) }
  return [...acc.entries()].map(([k, v]) => { const [modelId, category] = k.split('|'); return { modelId, category, score: mean(v) } })
}
export const METRIC_LABELS: Record<string, string> = { exact_match: 'Exact Match', precision: 'Precision', recall: 'Recall', f1: 'F1 Score', json_validity: 'JSON Validity', schema_validation: 'Schema Validation', semantic_similarity: 'Semantic Similarity', correctness: 'Correctness', relevance: 'Relevance', completeness: 'Completeness', faithfulness: 'Faithfulness', instruction_following: 'Instruction Following', latency: 'Latency', token_usage: 'Token Usage', cost: 'Estimated Cost', error_rate: 'Error Rate' }
