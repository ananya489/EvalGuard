import type { ActivityEvent, Baseline, Dataset, DatasetVersion, Experiment, ModelConfig, Project, QualityGate, TestCase } from '@/types'

export interface DB {
  projects: Project[]; datasets: Dataset[]; versions: DatasetVersion[]; userCases: Record<string, TestCase[]>
  models: ModelConfig[]; experiments: Experiment[]; baselines: Baseline[]; gates: QualityGate[]; activity: ActivityEvent[]
}
export interface ModelProfile { quality: number; latencyMs: number; tokens: number; costPer1k: number }
/** Behavioural profile used only by the mock evaluation simulator. */
export const PROFILES: Record<string, ModelProfile> = {
  mdl_gemini: { quality: 0.94, latencyMs: 820, tokens: 210, costPer1k: 0.0004 },
  mdl_llama_groq: { quality: 0.88, latencyMs: 410, tokens: 240, costPer1k: 0.0006 },
  mdl_qwen_ollama: { quality: 0.79, latencyMs: 1900, tokens: 260, costPer1k: 0 },
  mdl_deepseek: { quality: 0.91, latencyMs: 1350, tokens: 300, costPer1k: 0.0003 },
  mdl_custom_app: { quality: 0.85, latencyMs: 1100, tokens: 180, costPer1k: 0.001 },
}
export const DEFAULT_PROFILE: ModelProfile = { quality: 0.85, latencyMs: 1000, tokens: 220, costPer1k: 0.0005 }

const d = (day: number, h = 10) => new Date(Date.UTC(2026, 9, day, h, 15)).toISOString()
const M = ['correctness', 'relevance', 'completeness', 'semantic_similarity', 'f1', 'latency', 'token_usage', 'cost', 'error_rate']
const settings = { concurrency: 4, maxRetries: 2, timeoutSec: 30, judgeModelId: 'mdl_gemini' }
const exp = (id: string, name: string, projectId: string, datasetId: string, datasetVersion: number, modelIds: string[], n: number, status: Experiment['status'], progress: number, day: number, extra: Partial<Experiment> = {}): Experiment => ({
  id, name, projectId, datasetId, datasetVersion, modelIds, testCaseCount: n, progress, status, createdAt: d(day), simulated: true,
  metrics: extra.metrics ?? M, settings, thresholds: { correctness: 0.7 }, ...extra,
})

export function seedDb(): DB {
  const projects: Project[] = [
    { id: 'prj_cs_tutor', name: 'Computer Science AI Tutor', description: 'Tutoring assistant answering CS fundamentals and algorithm questions.', status: 'active', createdAt: d(1) },
    { id: 'prj_support', name: 'Customer Support Assistant', description: 'Ticket triage and agent-assist responses for the support desk.', status: 'active', createdAt: d(2) },
    { id: 'prj_docqa', name: 'Document Question Answering', description: 'Grounded Q&A over contracts and policy documents.', status: 'active', createdAt: d(3) },
  ]
  const ds = (id: string, projectId: string, name: string, format: 'csv' | 'json', v: number, validation: Dataset['validation'], c: number): Dataset => ({ id, projectId, name, format, currentVersion: v, validation, createdAt: d(c), updatedAt: d(c + 8) })
  const datasets: Dataset[] = [
    ds('ds_cs_fundamentals', 'prj_cs_tutor', 'CS Fundamentals Q&A', 'json', 3, 'valid', 1),
    ds('ds_algorithms', 'prj_cs_tutor', 'Algorithms Reasoning', 'csv', 2, 'valid', 4),
    ds('ds_support_tickets', 'prj_support', 'Support Ticket Triage', 'csv', 2, 'warnings', 5),
    ds('ds_refund_policy', 'prj_support', 'Refund Policy Q&A', 'json', 1, 'valid', 7),
    ds('ds_contract_qa', 'prj_docqa', 'Contract QA with Context', 'json', 2, 'valid', 6),
  ]
  const counts: Record<string, number[]> = { ds_cs_fundamentals: [18, 24, 24], ds_algorithms: [15, 20], ds_support_tickets: [20, 24], ds_refund_policy: [12], ds_contract_qa: [16, 20] }
  const versions: DatasetVersion[] = datasets.flatMap((x) => (counts[x.id] ?? [12]).map((c, i) => ({ id: `${x.id}_v${i + 1}`, datasetId: x.id, version: i + 1, testCaseCount: c, createdAt: d(Number(x.createdAt.slice(8, 10)) + i * 4), note: i === 0 ? 'Initial upload' : i === 2 ? 'Corrected answers (revised)' : 'Added edge cases' })))
  const mk = (id: string, displayName: string, provider: ModelConfig['provider'], modelId: string, baseUrl: string, execution: 'cloud' | 'local', latency: number, status: ModelConfig['status'] = 'connected'): ModelConfig => ({ id, displayName, provider, modelId, baseUrl, credentialRef: execution === 'local' ? 'none' : `secret://${id}`, execution, temperature: 0.2, maxOutputTokens: 1024, timeoutSec: 30, status, avgLatencyMs: latency, lastEvaluatedAt: d(24) })
  const models: ModelConfig[] = [
    mk('mdl_gemini', 'Gemini Flash', 'gemini', 'gemini-2.0-flash', 'https://generativelanguage.googleapis.com', 'cloud', 820),
    mk('mdl_llama_groq', 'Llama 3.3 70B (Groq)', 'groq', 'llama-3.3-70b-versatile', 'https://api.groq.com/openai/v1', 'cloud', 410),
    mk('mdl_qwen_ollama', 'Qwen 2.5 7B (Ollama)', 'ollama', 'qwen2.5:7b', 'http://localhost:11434', 'local', 1900, 'untested'),
    mk('mdl_deepseek', 'DeepSeek Chat', 'openai-compatible', 'deepseek-chat', 'https://api.deepseek.com/v1', 'cloud', 1350),
    mk('mdl_custom_app', 'Tutor App Endpoint', 'custom-http', 'tutor-app-v2', 'https://tutor.internal.example.com/api/answer', 'cloud', 1100, 'failed'),
  ]
  const experiments: Experiment[] = [
    exp('exp_001', 'Tutor v1 baseline sweep', 'prj_cs_tutor', 'ds_cs_fundamentals', 1, ['mdl_gemini', 'mdl_llama_groq', 'mdl_deepseek'], 18, 'completed', 1, 5),
    exp('exp_002', 'Tutor v2 model bake-off', 'prj_cs_tutor', 'ds_cs_fundamentals', 2, ['mdl_gemini', 'mdl_llama_groq', 'mdl_qwen_ollama', 'mdl_deepseek'], 24, 'completed', 1, 9),
    exp('exp_003', 'Tutor baseline - Gemini', 'prj_cs_tutor', 'ds_cs_fundamentals', 2, ['mdl_gemini'], 24, 'completed', 1, 12),
    exp('exp_004', 'Tutor candidate - prompt rewrite', 'prj_cs_tutor', 'ds_cs_fundamentals', 2, ['mdl_gemini'], 24, 'completed', 1, 20, { seedShift: -0.22, description: 'Rewrote the system prompt to be more concise (simulated regression).' }),
    exp('exp_005', 'Support triage comparison', 'prj_support', 'ds_support_tickets', 2, ['mdl_gemini', 'mdl_llama_groq', 'mdl_custom_app'], 24, 'completed', 1, 11),
    exp('exp_006', 'Refund policy QA', 'prj_support', 'ds_refund_policy', 1, ['mdl_llama_groq', 'mdl_deepseek'], 12, 'completed', 1, 14, { metrics: [...M, 'faithfulness'] }),
    exp('exp_007', 'Support endpoint canary', 'prj_support', 'ds_support_tickets', 2, ['mdl_custom_app'], 24, 'partially_completed', 1, 16, { seedShift: -0.05 }),
    exp('exp_008', 'Contract QA faithfulness', 'prj_docqa', 'ds_contract_qa', 2, ['mdl_gemini', 'mdl_deepseek', 'mdl_custom_app'], 20, 'completed', 1, 13, { metrics: [...M, 'faithfulness'] }),
    exp('exp_009', 'Contract QA - Qwen local', 'prj_docqa', 'ds_contract_qa', 2, ['mdl_qwen_ollama'], 20, 'failed', 0.3, 15, { metrics: [...M, 'faithfulness'] }),
    exp('exp_010', 'Algorithms reasoning sweep', 'prj_cs_tutor', 'ds_algorithms', 2, ['mdl_gemini', 'mdl_llama_groq', 'mdl_deepseek'], 20, 'running', 0.55, 24),
    exp('exp_011', 'Doc QA nightly - baseline', 'prj_docqa', 'ds_contract_qa', 2, ['mdl_gemini'], 20, 'completed', 1, 18, { metrics: [...M, 'faithfulness'] }),
    exp('exp_012', 'Doc QA nightly - candidate', 'prj_docqa', 'ds_contract_qa', 2, ['mdl_gemini'], 20, 'completed', 1, 22, { metrics: [...M, 'faithfulness'], seedShift: -0.03 }),
    exp('exp_013', 'Support queue v3', 'prj_support', 'ds_support_tickets', 2, ['mdl_gemini'], 24, 'queued', 0, 24),
    exp('exp_014', 'Algorithms local trial', 'prj_cs_tutor', 'ds_algorithms', 1, ['mdl_qwen_ollama'], 15, 'cancelled', 0.2, 19),
  ]
  const baselines: Baseline[] = [
    { projectId: 'prj_cs_tutor', experimentId: 'exp_003', setAt: d(12) },
    { projectId: 'prj_docqa', experimentId: 'exp_011', setAt: d(18) },
  ]
  const g = (id: string, projectId: string, name: string, metric: QualityGate['metric'], threshold: number, enabled = true): QualityGate => ({ id, projectId, name, metric, threshold, enabled })
  const gates: QualityGate[] = [
    g('gate_1', 'prj_cs_tutor', 'Minimum correctness', 'correctness_min', 0.85),
    g('gate_2', 'prj_cs_tutor', 'Maximum correctness regression', 'correctness_drop_max', 5),
    g('gate_3', 'prj_cs_tutor', 'Maximum average latency', 'latency_max_ms', 2000),
    g('gate_4', 'prj_support', 'Minimum pass rate', 'pass_rate_min', 0.9),
    g('gate_5', 'prj_support', 'Maximum error rate', 'error_rate_max', 0.02),
    g('gate_6', 'prj_docqa', 'Maximum evaluation cost', 'cost_max_usd', 0.5, false),
  ]
  const ev = (i: number, day: number, type: ActivityEvent['type'], severity: ActivityEvent['severity'], resource: string, description: string, details?: Record<string, unknown>): ActivityEvent => ({ id: `evt_${i}`, timestamp: d(day, 8 + (i % 9)), type, severity, resource, description, details })
  const activity: ActivityEvent[] = [
    ev(1, 1, 'dataset', 'info', 'ds_cs_fundamentals', 'Dataset "CS Fundamentals Q&A" uploaded (v1, 18 cases)'),
    ev(2, 3, 'model', 'info', 'mdl_gemini', 'Model configuration "Gemini Flash" created'),
    ev(3, 3, 'model', 'info', 'mdl_llama_groq', 'Model configuration "Llama 3.3 70B (Groq)" created'),
    ev(4, 5, 'experiment', 'info', 'exp_001', 'Experiment "Tutor v1 baseline sweep" created'),
    ev(5, 5, 'evaluation', 'info', 'exp_001', 'Experiment "Tutor v1 baseline sweep" completed'),
    ev(6, 9, 'evaluation', 'info', 'exp_002', 'Experiment "Tutor v2 model bake-off" completed'),
    ev(7, 12, 'evaluation', 'info', 'exp_003', 'Baseline experiment set for Computer Science AI Tutor'),
    ev(8, 15, 'request', 'error', 'mdl_qwen_ollama', 'Connection refused at http://localhost:11434', { status: 'ECONNREFUSED', retries: 2 }),
    ev(9, 15, 'evaluation', 'error', 'exp_009', 'Experiment "Contract QA - Qwen local" failed after repeated provider errors'),
    ev(10, 16, 'worker', 'warning', 'exp_007', 'Provider rate limit encountered on Tutor App Endpoint; retry scheduled', { http: 429 }),
    ev(11, 16, 'evaluation', 'warning', 'exp_007', 'Experiment "Support endpoint canary" partially completed (error rate above 2%)'),
    ev(12, 20, 'regression', 'error', 'exp_004', 'Regression detected: correctness down vs baseline "Tutor baseline - Gemini"', { gate: 'correctness_drop_max', threshold: '5 pp' }),
    ev(13, 22, 'regression', 'warning', 'exp_012', 'Minor correctness drop vs "Doc QA nightly - baseline"'),
    ev(14, 24, 'model', 'warning', 'mdl_custom_app', 'Connection test failed for "Tutor App Endpoint"', { status: 502 }),
    ev(15, 24, 'worker', 'info', 'exp_010', 'Worker claimed evaluation job batch for "Algorithms reasoning sweep"'),
  ]
  return { projects, datasets, versions, userCases: {}, models, experiments, baselines, gates, activity }
}
