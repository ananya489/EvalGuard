import type { EvaluationResult, Experiment, MetricScore, TestCase } from '@/types'
import { DEFAULT_PROFILE, PROFILES } from './seed'
import { rng, shuffle } from './rng'

const NON_SCORED = new Set(['latency', 'token_usage', 'cost', 'error_rate'])
const clamp = (n: number) => Math.max(0, Math.min(1, n))

/** Deterministic simulated results: a pure function of the experiment + its test cases. */
export function generateResults(exp: Experiment, cases: TestCase[]): EvaluationResult[] {
  const selected = exp.caseIds ? cases.filter((c) => exp.caseIds!.includes(c.id)) : cases
  const out: EvaluationResult[] = []
  const done = exp.status === 'running' || exp.status === 'queued' || exp.status === 'cancelled' || exp.status === 'failed' ? Math.floor(exp.progress * selected.length) : selected.length
  const threshold = exp.thresholds?.correctness ?? 0.7
  for (const modelId of exp.modelIds) {
    const prof = PROFILES[modelId] ?? DEFAULT_PROFILE
    const r = rng(`${exp.id}:${modelId}`)
    const quality = clamp(prof.quality + (exp.seedShift ?? 0))
    const failCount = Math.round((1 - quality) * selected.length)
    const failing = new Set(shuffle(selected.map((c) => c.id), r).slice(0, failCount))
    const errRate = exp.status === 'partially_completed' ? 0.12 : exp.status === 'failed' ? 0.25 : 0.01
    selected.slice(0, done).forEach((c) => {
      const failed = failing.has(c.id)
      const isError = r() < errRate && failed
      const correctness = failed ? 0.2 + r() * 0.45 : 0.82 + r() * 0.18
      const latencyMs = Math.round(prof.latencyMs * (0.6 + r() * 0.9) + (r() < 0.06 ? prof.latencyMs * 2 : 0))
      const tokens = Math.round(prof.tokens * (0.7 + r() * 0.7))
      const scoreFor = (m: string): number => {
        switch (m) {
          case 'exact_match': return failed || r() > 0.55 ? 0 : 1
          case 'json_validity': case 'schema_validation': return r() < 0.97 ? 1 : 0
          case 'faithfulness': return clamp(correctness + (r() - 0.5) * 0.12)
          case 'correctness': return correctness
          default: return clamp(correctness + (r() - 0.5) * 0.14)
        }
      }
      const scores: MetricScore[] = isError ? [] : exp.metrics.filter((m) => !NON_SCORED.has(m) && (m !== 'faithfulness' || c.context)).map((m) => ({ metric: m, value: scoreFor(m), passed: scoreFor(m) >= (exp.thresholds?.[m] ?? 0.7), threshold: exp.thresholds?.[m] ?? 0.7 }))
      if (!isError && !scores.some((s) => s.metric === 'correctness')) scores.unshift({ metric: 'correctness', value: correctness, passed: correctness >= threshold, threshold })
      const cs = scores.find((s) => s.metric === 'correctness')?.value ?? 0
      const half = c.expected_output.slice(0, Math.max(12, Math.floor(c.expected_output.length * 0.5)))
      out.push({
        jobId: `${exp.id}-${modelId}-${c.id}`, experimentId: exp.id, modelId, testCaseId: c.id,
        generatedAnswer: isError ? '' : failed ? `${half.trim()}... (answer incomplete / partially incorrect) [simulated]` : `${c.expected_output} [simulated]`,
        scores, passed: !isError && cs >= threshold, latencyMs: isError ? prof.latencyMs * 3 : latencyMs, tokens: isError ? 0 : tokens,
        judgeExplanation: isError ? undefined : failed ? 'Simulated judge: the response omits key details from the reference answer and is partially incorrect.' : 'Simulated judge: the response matches the reference answer and covers all key points.',
        error: isError ? (r() < 0.5 ? 'Provider rate limit (HTTP 429) after max retries' : 'Request timeout') : undefined,
      })
    })
  }
  return out
}
