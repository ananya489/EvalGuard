import type { ActivityEvent, Baseline, Dataset, DatasetVersion, EvaluationResult, Experiment, LogLine, MetricDelta, ModelConfig, Project, QualityGate, RegressionReport, TestCase } from '@/types'

export interface NewExperimentInput { name: string; description?: string; projectId: string; datasetId: string; datasetVersion: number; modelIds: string[]; caseIds: string[]; metrics: string[]; thresholds: Record<string, number>; settings: NonNullable<Experiment['settings']> }
export type NewModelInput = Omit<ModelConfig, 'id' | 'status' | 'avgLatencyMs' | 'lastEvaluatedAt'>
export interface RegressionDetail extends RegressionReport { issues: string[]; categoryDeltas: { category: string; baseline: number; candidate: number; deltaPoints: number }[]; deltas: MetricDelta[] }

/** Provisional contract. A FastAPI backend should satisfy this interface (see httpApi.ts for the route mapping). */
export interface Api {
  projects: { list(): Promise<Project[]>; get(id: string): Promise<Project>; create(p: Pick<Project, 'name' | 'description' | 'status'>): Promise<Project>; update(id: string, patch: Partial<Project>): Promise<Project>; remove(id: string): Promise<void>; setBaseline(projectId: string, experimentId: string): Promise<void> }
  datasets: { list(): Promise<Dataset[]>; get(id: string): Promise<Dataset>; versions(id: string): Promise<DatasetVersion[]>; cases(id: string, version: number): Promise<TestCase[]>; create(i: { projectId: string; name: string; format: 'csv' | 'json'; cases: TestCase[]; totalRecords: number; note?: string }): Promise<Dataset>; addVersion(id: string, i: { cases: TestCase[]; totalRecords: number; note?: string }): Promise<DatasetVersion> }
  models: { list(): Promise<ModelConfig[]>; create(i: NewModelInput): Promise<ModelConfig>; update(id: string, patch: Partial<ModelConfig>): Promise<ModelConfig>; remove(id: string): Promise<void>; testConnection(id: string): Promise<{ ok: boolean; latencyMs: number; message: string }> }
  experiments: { list(): Promise<Experiment[]>; get(id: string): Promise<Experiment>; create(i: NewExperimentInput): Promise<Experiment>; update(id: string, patch: Partial<Experiment>): Promise<Experiment>; cancel(id: string): Promise<Experiment>; retry(id: string): Promise<Experiment>; remove(id: string): Promise<void>; results(id: string): Promise<EvaluationResult[]>; cases(id: string): Promise<TestCase[]>; logs(id: string): Promise<LogLine[]> }
  regressions: { baselines(): Promise<Baseline[]>; compare(baselineId: string, candidateId: string): Promise<RegressionDetail> }
  qualityGates: { list(): Promise<QualityGate[]>; create(g: Omit<QualityGate, 'id'>): Promise<QualityGate>; update(id: string, patch: Partial<QualityGate>): Promise<QualityGate>; remove(id: string): Promise<void> }
  activity: { list(): Promise<ActivityEvent[]> }
}
