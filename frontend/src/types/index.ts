export type ID = string
export type Provider = "gemini" | "groq" | "ollama" | "openai-compatible" | "custom-http"
export type ExperimentStatus = "created" | "queued" | "running" | "completed" | "partially_completed" | "failed" | "cancelled"
export type Severity = "info" | "warning" | "error"

export interface User { id: ID; name: string; email: string; role: string }
export interface Project { id: ID; name: string; description: string; status: "active" | "archived"; baselineExperimentId?: ID; baselineScore?: number; lastEvaluationAt?: string; createdAt: string }
export interface Dataset { id: ID; projectId: ID; name: string; format: "csv" | "json"; currentVersion: number; validation: "valid" | "warnings" | "invalid"; createdAt: string; updatedAt: string }
export interface DatasetVersion { id: ID; datasetId: ID; version: number; testCaseCount: number; createdAt: string; note?: string }
export interface TestCase { id: string; input: string; expected_output: string; context?: string; category?: string; metadata?: Record<string, unknown> }
export interface ModelConfig { id: ID; displayName: string; provider: Provider; modelId: string; baseUrl: string; credentialRef: string; execution: "cloud" | "local"; temperature: number; maxOutputTokens: number; timeoutSec: number; systemPrompt?: string; status: "connected" | "untested" | "failed"; avgLatencyMs?: number; lastEvaluatedAt?: string }
export interface Experiment { id: ID; name: string; projectId: ID; datasetId: ID; datasetVersion: number; modelIds: ID[]; testCaseCount: number; progress: number; status: ExperimentStatus; avgScore?: number; durationSec?: number; createdAt: string; simulated: boolean; metrics: string[]; description?: string; thresholds?: Record<string, number>; settings?: ExperimentSettings; caseIds?: string[]; seedShift?: number; summary?: ExperimentSummary }
export interface EvaluationJob { id: ID; experimentId: ID; testCaseId: string; modelId: ID; status: "pending" | "running" | "completed" | "failed"; retries: number }
export interface MetricScore { metric: string; value: number; passed: boolean; threshold?: number }
export interface EvaluationResult { jobId: ID; experimentId: ID; modelId: ID; testCaseId: string; generatedAnswer: string; scores: MetricScore[]; judgeExplanation?: string; passed: boolean; latencyMs: number; tokens: number; error?: string }
export interface Baseline { projectId: ID; experimentId: ID; setAt: string }
export interface RegressionReport { id: ID; baselineId: ID; candidateId: ID; compatible: boolean; deltas: MetricDelta[]; newlyFailed: string[]; improved: string[]; gatePassed: boolean }
export interface MetricDelta { metric: string; baseline: number; candidate: number; deltaPoints: number; deltaRelativePct: number; severity: "none" | "minor" | "major" | "critical" }
export type GateMetric = "correctness_min" | "pass_rate_min" | "correctness_drop_max" | "latency_max_ms" | "error_rate_max" | "cost_max_usd"
export interface QualityGate { id: ID; projectId: ID; name: string; metric: GateMetric; threshold: number; enabled: boolean }
export interface ApiResult<T> { data: T }
export interface Paginated<T> { items: T[]; total: number; page: number; pageSize: number }

export interface ModelStats { modelId: ID; n: number; correctness: number; relevance: number; completeness: number; semantic: number; faithfulness?: number; passRate: number; avgLatencyMs: number; p95LatencyMs: number; tokens: number; costUsd: number; errorRate: number }
export interface ExperimentSummary { responses: number; correctness: number; passRate: number; avgLatencyMs: number; tokens: number; costUsd: number; errorRate: number; byModel: ModelStats[] }
export interface ExperimentSettings { concurrency: number; maxRetries: number; timeoutSec: number; judgeModelId?: ID; budgetUsd?: number }
export interface ActivityEvent { id: ID; timestamp: string; type: 'project' | 'dataset' | 'model' | 'experiment' | 'job' | 'worker' | 'auth' | 'evaluation' | 'request' | 'regression'; severity: Severity; resource: string; description: string; details?: Record<string, unknown> }
export interface LogLine { ts: string; level: 'INFO' | 'WARN' | 'ERROR'; message: string }
