/**
 * Backend (FastAPI) data shapes and pure mappers to the frontend domain types.
 * Mapping happens here so backend contracts never change to fit the UI.
 */
import type { RegressionDetail } from './types'
import type { ActivityEvent, Baseline, Dataset, DatasetVersion, EvaluationResult, Experiment, ExperimentStatus, ExperimentSummary, LogLine, MetricScore, MetricDelta, ModelConfig, ModelStats, Project, Provider, QualityGate, TestCase } from '@/types'

// Backend DTOs

export interface Page<T> { items: T[]; total: number; limit: number; offset: number }
export interface ProjectDto { id: string; name: string; description: string | null; created_at: string; updated_at: string }
export interface DatasetDto { id: string; project_id: string; name: string; description: string | null; created_at: string; updated_at: string }
export interface VersionDto { id: string; dataset_id: string; version_number: number; source_format: 'csv' | 'json'; checksum: string; test_case_count: number; notes: string | null; created_at: string }
export interface TestCaseDto { id: string; dataset_version_id: string; input: string; expected_output: string; context: string | null; category: string | null; metadata: Record<string, unknown> | null; position: number; created_at: string }
export interface ModelDto { id: string; name: string; provider: BackendProvider; model_identifier: string; description: string | null; default_temperature: number; default_max_tokens: number; timeout_seconds: number; input_cost_per_million: string | null; output_cost_per_million: string | null; is_active: boolean; created_at: string; updated_at: string }
export interface SnapshotDto { id: string; experiment_id: string; llm_model_id: string; model_name: string; provider: BackendProvider; model_identifier: string; temperature: number; max_tokens: number; timeout_seconds: number }
export type BackendStatus = 'draft' | 'queued' | 'running' | 'completed' | 'failed' | 'cancelled'
export type BackendMetric = 'exact_match' | 'token_f1' | 'semantic_similarity' | 'llm_judge'
export interface ExperimentDto { id: string; project_id: string; dataset_version_id: string; name: string; description: string | null; status: BackendStatus; metrics: BackendMetric[]; system_prompt: string | null; test_case_count: number; total_tasks: number; created_at: string; updated_at: string; started_at: string | null; completed_at: string | null; judge_llm_model_id: string | null; models?: SnapshotDto[] }
export interface ProgressDto { experiment_id: string; experiment_status: BackendStatus; total_jobs: number; queued: number; running: number; succeeded: number; failed: number; cancelled: number; finished: number; progress_percent: number }
export interface JobDto { id: string; experiment_model_id: string; test_case_id: string; status: 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled'; attempt_count: number; max_attempts: number; worker_id: string | null; last_error_code: string | null; updated_at: string; completed_at: string | null }
export interface ScoreViewDto { score: number | null; error_code: string | null; details: Record<string, unknown> | null }
export interface ResultDto { job_id: string; job_status: JobDto['status']; attempt_count: number; last_error_code: string | null; experiment_model_id: string; model_name: string; test_case_id: string; test_case_position: number; response_text: string | null; input_tokens: number | null; output_tokens: number | null; latency_ms: number | null; cost_usd: string | null; scores: Partial<Record<BackendMetric, ScoreViewDto>> }
export interface MetricSummaryDto { metric: BackendMetric; mean: number | null; min: number | null; max: number | null; scored: number; errors: number }
export interface AggregateDto { jobs: { total: number; queued: number; running: number; succeeded: number; failed: number; cancelled: number }; results: number; metrics: MetricSummaryDto[]; latency: { mean_ms: number | null; p50_ms: number | null; p95_ms: number | null }; tokens: { input_total: number | null; output_total: number | null }; cost: { total_usd: string | null } }
export interface SummaryDto { experiment_id: string; is_final: boolean; primary_metric: BackendMetric; overall: AggregateDto; models: (AggregateDto & { experiment_model_id: string; rank: number | null })[] }

export interface ActivityDto { id: string; occurred_at: string; event_type: 'project' | 'dataset' | 'model' | 'experiment' | 'job' | 'worker' | 'auth'; action: string; severity: 'info' | 'warning' | 'error'; resource_type: string; resource_id: string; project_id: string | null; experiment_id: string | null; message: string; details: Record<string, unknown> | null }

// Module 15: cross-project list endpoints
export interface DatasetSummaryDto extends DatasetDto { version_count: number; latest_version_id: string | null; latest_version_number: number | null; latest_source_format: 'csv' | 'json' | null; latest_test_case_count: number | null }
export interface ExperimentOverviewDto extends ExperimentDto { dataset_id: string; dataset_version_number: number; models: SnapshotDto[]; progress: { total_jobs: number; finished: number; failed: number; progress_percent: number } }

export const mapDatasetSummary = (d: DatasetSummaryDto): Dataset => ({ id: d.id, projectId: d.project_id, name: d.name, format: d.latest_source_format ?? 'json', currentVersion: d.latest_version_number ?? 0, validation: 'valid', createdAt: d.created_at, updatedAt: d.updated_at })

export type BackendProvider = 'gemini' | 'groq' | 'ollama'
export const BACKEND_PROVIDERS: readonly Provider[] = ['gemini', 'groq', 'ollama']

// Metrics: the backend scores four metrics; the UI has its own vocabulary.

const TO_UI_METRIC: Record<BackendMetric, string> = { exact_match: 'exact_match', token_f1: 'f1', semantic_similarity: 'semantic_similarity', llm_judge: 'correctness' }
const TO_BACKEND_METRIC: Record<string, BackendMetric> = { exact_match: 'exact_match', f1: 'token_f1', precision: 'token_f1', recall: 'token_f1', semantic_similarity: 'semantic_similarity', correctness: 'llm_judge' }
/** Operational metrics are always measured by the backend, never "selected". */
export const OPERATIONAL_METRICS = new Set(['latency', 'token_usage', 'cost', 'error_rate'])
/** UI metric keys that the backend can score. */
export const BACKEND_SUPPORTED_UI_METRICS = new Set(['exact_match', 'f1', 'semantic_similarity', 'correctness'])

export const toUiMetric = (m: BackendMetric): string => TO_UI_METRIC[m] ?? m

export function toBackendMetrics(uiMetrics: string[]): { metrics: BackendMetric[]; unsupported: string[] } {
  const metrics: BackendMetric[] = [], unsupported: string[] = []
  for (const m of uiMetrics) {
    if (OPERATIONAL_METRICS.has(m)) continue
    const b = TO_BACKEND_METRIC[m]
    if (!b) unsupported.push(m)
    else if (!metrics.includes(b)) metrics.push(b)
  }
  return { metrics, unsupported }
}

// Mappers

export const mapProject = (p: ProjectDto): Project => ({ id: p.id, name: p.name, description: p.description ?? '', status: 'active', createdAt: p.created_at })

export function mapDataset(d: DatasetDto, versions: VersionDto[]): Dataset {
  const latest = versions.reduce<VersionDto | undefined>((a, v) => (!a || v.version_number > a.version_number ? v : a), undefined)
  return { id: d.id, projectId: d.project_id, name: d.name, format: latest?.source_format ?? 'json', currentVersion: latest?.version_number ?? 0, validation: 'valid', createdAt: d.created_at, updatedAt: d.updated_at }
}

export const mapVersion = (v: VersionDto): DatasetVersion => ({ id: v.id, datasetId: v.dataset_id, version: v.version_number, testCaseCount: v.test_case_count, createdAt: v.created_at, note: v.notes ?? undefined })

export const mapTestCase = (c: TestCaseDto): TestCase => ({ id: c.id, input: c.input, expected_output: c.expected_output, context: c.context ?? undefined, category: c.category ?? undefined, metadata: c.metadata ?? undefined })

/** Serialize cases as the JSON file format the backend dataset parser accepts. */
export const casesToJsonFile = (cases: TestCase[]): string => JSON.stringify(cases.map((c) => ({ input: c.input, expected_output: c.expected_output, ...(c.context ? { context: c.context } : {}), ...(c.category ? { category: c.category } : {}), ...(c.metadata ? { metadata: c.metadata } : {}) })))

export function mapModel(m: ModelDto): ModelConfig {
  const local = m.provider === 'ollama'
  return {
    id: m.id, displayName: m.is_active ? m.name : `${m.name} (inactive)`, provider: m.provider, modelId: m.model_identifier,
    // Endpoint and credentials live in backend settings; show where, never the secret.
    baseUrl: local ? 'OLLAMA_BASE_URL' : '', credentialRef: local ? '' : `${m.provider.toUpperCase()}_API_KEY`,
    execution: local ? 'local' : 'cloud', temperature: m.default_temperature, maxOutputTokens: m.default_max_tokens, timeoutSec: m.timeout_seconds,
    systemPrompt: undefined, status: 'untested',
  }
}

export const mapStatus = (s: BackendStatus): ExperimentStatus => (s === 'draft' ? 'created' : s)

const num = (v: number | string | null | undefined): number | undefined => (v === null || v === undefined ? undefined : Number(v))
const metricMean = (a: AggregateDto, m: BackendMetric): number => a.metrics.find((x) => x.metric === m)?.mean ?? NaN

function stats(a: AggregateDto, primary: BackendMetric): Omit<ModelStats, 'modelId'> {
  const judge = metricMean(a, 'llm_judge')
  return {
    n: a.results,
    // "Correctness" is the judge score when selected, otherwise the primary metric.
    correctness: Number.isNaN(judge) ? metricMean(a, primary) : judge,
    relevance: NaN, completeness: NaN, semantic: metricMean(a, 'semantic_similarity'),
    passRate: NaN, avgLatencyMs: a.latency.mean_ms ?? 0, p95LatencyMs: a.latency.p95_ms ?? 0,
    tokens: (a.tokens.input_total ?? 0) + (a.tokens.output_total ?? 0), costUsd: num(a.cost.total_usd) ?? 0,
    errorRate: a.jobs.total ? a.jobs.failed / a.jobs.total : 0,
  }
}

export function mapSummary(s: SummaryDto, snapshots: SnapshotDto[]): ExperimentSummary {
  const llmId = new Map(snapshots.map((x) => [x.id, x.llm_model_id]))
  const overall = stats(s.overall, s.primary_metric)
  return {
    responses: overall.n, correctness: overall.correctness, passRate: NaN, avgLatencyMs: overall.avgLatencyMs,
    tokens: overall.tokens, costUsd: overall.costUsd, errorRate: overall.errorRate,
    byModel: s.models.map((m) => ({ modelId: llmId.get(m.experiment_model_id) ?? m.experiment_model_id, ...stats(m, s.primary_metric) })),
  }
}

export interface VersionRef { datasetId: string; version: number }

export function mapExperiment(e: ExperimentDto, opts: { progress?: ProgressDto; summary?: SummaryDto; version?: VersionRef }): Experiment {
  const snapshots = e.models ?? []
  const started = e.started_at ? Date.parse(e.started_at) : undefined
  const ended = e.completed_at ? Date.parse(e.completed_at) : undefined
  const summary = opts.summary && opts.summary.overall.results > 0 ? mapSummary(opts.summary, snapshots) : undefined
  return {
    id: e.id, name: e.name, description: e.description ?? undefined, projectId: e.project_id,
    datasetId: opts.version?.datasetId ?? '', datasetVersion: opts.version?.version ?? 0,
    modelIds: snapshots.map((m) => m.llm_model_id), testCaseCount: e.test_case_count,
    progress: opts.progress ? opts.progress.progress_percent / 100 : e.status === 'completed' ? 1 : 0,
    status: mapStatus(e.status), avgScore: summary?.correctness, simulated: false,
    durationSec: started !== undefined && ended !== undefined ? Math.max(0, Math.round((ended - started) / 1000)) : undefined,
    createdAt: e.created_at, metrics: e.metrics.map(toUiMetric),
    settings: { concurrency: 0, maxRetries: 0, timeoutSec: snapshots[0]?.timeout_seconds ?? 0, judgeModelId: e.judge_llm_model_id ?? undefined },
    summary,
  }
}

export function mapResult(r: ResultDto, experimentId: string, snapshots: SnapshotDto[]): EvaluationResult {
  const llmId = new Map(snapshots.map((x) => [x.id, x.llm_model_id]))
  const scores: MetricScore[] = (Object.entries(r.scores) as [BackendMetric, ScoreViewDto][])
    .filter(([, v]) => v.score !== null)
    .map(([m, v]) => ({ metric: toUiMetric(m), value: v.score as number, passed: (v.score as number) >= 0.5 }))
  const judge = r.scores.llm_judge?.details?.reason
  const failed = r.job_status === 'failed' || r.job_status === 'cancelled'
  return {
    jobId: r.job_id, experimentId, modelId: llmId.get(r.experiment_model_id) ?? r.experiment_model_id, testCaseId: r.test_case_id,
    generatedAnswer: r.response_text ?? '', scores, judgeExplanation: typeof judge === 'string' ? judge : undefined,
    passed: !failed && scores.length > 0 && scores.every((s) => s.passed),
    latencyMs: r.latency_ms ?? 0, tokens: (r.input_tokens ?? 0) + (r.output_tokens ?? 0),
    error: failed ? r.last_error_code ?? r.job_status : undefined,
  }
}

export function jobLogLine(j: JobDto, modelName: string): LogLine {
  const level: LogLine['level'] = j.status === 'failed' ? 'ERROR' : j.attempt_count > 1 || j.last_error_code ? 'WARN' : 'INFO'
  const error = j.last_error_code ? ` – ${j.last_error_code}` : ''
  return { ts: j.completed_at ?? j.updated_at, level, message: `Job ${j.id.slice(0, 8)} · ${modelName} · ${j.status} (attempt ${j.attempt_count}/${j.max_attempts})${error}` }
}

export function mapActivity(a: ActivityDto): ActivityEvent {
  return {
    id: a.id, timestamp: a.occurred_at, type: a.event_type, severity: a.severity,
    resource: `${a.resource_type}:${a.resource_id.slice(0, 8)}`, description: a.message,
    details: { action: a.action, resource_id: a.resource_id, project_id: a.project_id, experiment_id: a.experiment_id, ...(a.details ?? {}) },
  }
}

const LOG_LEVEL: Record<ActivityDto['severity'], LogLine['level']> = { info: 'INFO', warning: 'WARN', error: 'ERROR' }

export const activityLogLine = (a: ActivityDto): LogLine => ({ ts: a.occurred_at, level: LOG_LEVEL[a.severity], message: a.message })

// Module 12: baselines, quality gates and regression comparison

export interface BaselineDto { project_id: string; experiment_id: string; set_at: string }
export interface GateDto { id: string; project_id: string; name: string; metric: QualityGate['metric']; threshold: number; enabled: boolean; created_at: string; updated_at: string }
export interface GateResultDto { gate_id: string; name: string; metric: QualityGate['metric']; threshold: number; actual: number | null; status: 'passed' | 'failed' | 'skipped'; reason: string }
export interface GateCheckDto { experiment_id: string; baseline_experiment_id: string | null; passed: boolean; results: GateResultDto[] }
export interface DeltaDto { metric: string; baseline: number | null; candidate: number | null; delta_points: number | null; delta_relative_pct: number | null; severity: MetricDelta['severity'] }
export interface CaseChangeDto { test_case_id: string; llm_model_id: string; position: number; input: string; baseline_score: number | null; candidate_score: number | null }
export interface RegressionDto { baseline_id: string; candidate_id: string; compatible: boolean; issues: string[]; deltas: DeltaDto[]; newly_failed: CaseChangeDto[]; improved: CaseChangeDto[]; category_deltas: { category: string; baseline: number | null; candidate: number | null; delta_points: number | null }[]; gate_check: GateCheckDto }

export const mapBaseline = (b: BaselineDto): Baseline => ({ projectId: b.project_id, experimentId: b.experiment_id, setAt: b.set_at })

export const mapGate = (g: GateDto): QualityGate => ({ id: g.id, projectId: g.project_id, name: g.name, metric: g.metric, threshold: g.threshold, enabled: g.enabled })

/** Gate check results in the shape the quality gates page renders. */
export const mapGateResults = (c: GateCheckDto, projectId: string) => c.results.map((r) => ({
  gate: { id: r.gate_id, projectId, name: r.name, metric: r.metric, threshold: r.threshold, enabled: true },
  passed: r.status !== 'failed', actual: r.actual,
  reason: r.status === 'skipped' ? `Skipped: ${r.reason}` : r.reason,
}))

// The judge delta is already reported as "correctness".
const DELTA_METRIC: Record<string, string | null> = { correctness: 'correctness', pass_rate: 'pass_rate', exact_match: 'exact_match', token_f1: 'f1', semantic_similarity: 'semantic_similarity', llm_judge: null }
const uniqueCases = (rows: CaseChangeDto[]) => [...new Set(rows.map((r) => r.test_case_id))]
const nz = (v: number | null) => v ?? NaN

export function mapRegression(r: RegressionDto): RegressionDetail {
  const deltas: MetricDelta[] = r.deltas.flatMap((d) => {
    const metric = DELTA_METRIC[d.metric] === undefined ? d.metric : DELTA_METRIC[d.metric]
    return metric === null ? [] : [{ metric, baseline: nz(d.baseline), candidate: nz(d.candidate), deltaPoints: d.delta_points ?? 0, deltaRelativePct: d.delta_relative_pct ?? 0, severity: d.severity }]
  })
  return {
    id: `${r.baseline_id}:${r.candidate_id}`, baselineId: r.baseline_id, candidateId: r.candidate_id, compatible: r.compatible,
    deltas, newlyFailed: uniqueCases(r.newly_failed), improved: uniqueCases(r.improved), gatePassed: r.gate_check.passed, issues: r.issues,
    categoryDeltas: r.category_deltas.map((c) => ({ category: c.category, baseline: nz(c.baseline), candidate: nz(c.candidate), deltaPoints: c.delta_points ?? 0 })),
  }
}
