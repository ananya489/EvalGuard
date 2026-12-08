/** In-memory stand-in for the FastAPI backend, served through a stubbed fetch. */
import { vi } from 'vitest'

const T = '2026-12-08T10:00:00Z'
const page = <X>(items: X[], url: URL) => {
  const limit = Number(url.searchParams.get('limit') ?? 10), offset = Number(url.searchParams.get('offset') ?? 0)
  return { items: items.slice(offset, offset + limit), total: items.length, limit, offset }
}

export const ids = { project: 'p1', dataset: 'd1', version: 'v1', model: 'm1', judge: 'm2', snapshot: 's1', experiment: 'e1', job: 'j1', case: 'c1' }

export function seed() {
  return {
    projects: [{ id: ids.project, name: 'Networking Evaluation', description: null, created_at: T, updated_at: T }],
    datasets: [{ id: ids.dataset, project_id: ids.project, name: 'Networking QA', description: null, created_at: T, updated_at: T }],
    versions: [{ id: ids.version, dataset_id: ids.dataset, version_number: 1, source_format: 'csv', checksum: 'a'.repeat(64), test_case_count: 1, notes: null, created_at: T }],
    cases: [{ id: ids.case, dataset_version_id: ids.version, input: 'What is TCP?', expected_output: 'Transmission Control Protocol', context: null, category: 'Networking', metadata: null, position: 1, created_at: T }],
    models: [
      { id: ids.model, name: 'Local Qwen', provider: 'ollama', model_identifier: 'qwen2.5:7b', description: null, default_temperature: 0.3, default_max_tokens: 1024, timeout_seconds: 60, input_cost_per_million: null, output_cost_per_million: null, is_active: true, created_at: T, updated_at: T },
      { id: ids.judge, name: 'Groq Judge', provider: 'groq', model_identifier: 'llama-3.1-8b', description: null, default_temperature: 0, default_max_tokens: 512, timeout_seconds: 30, input_cost_per_million: '0.05', output_cost_per_million: '0.08', is_active: false, created_at: T, updated_at: T },
    ],
    experiments: [{
      id: ids.experiment, project_id: ids.project, dataset_version_id: ids.version, name: 'Networking Benchmark', description: null, status: 'completed', metrics: ['token_f1', 'llm_judge'],
      system_prompt: null, test_case_count: 1, total_tasks: 1, created_at: T, updated_at: T, started_at: '2026-12-08T10:00:00Z', completed_at: '2026-12-08T10:00:30Z', judge_llm_model_id: ids.judge,
      models: [{ id: ids.snapshot, experiment_id: ids.experiment, llm_model_id: ids.model, model_name: 'Local Qwen', provider: 'ollama', model_identifier: 'qwen2.5:7b', temperature: 0.3, max_tokens: 1024, timeout_seconds: 60 }],
    }],
  }
}

const aggregate = {
  jobs: { total: 1, queued: 0, running: 0, succeeded: 1, failed: 0, cancelled: 0 }, results: 1,
  metrics: [{ metric: 'token_f1', mean: 0.8, min: 0.8, max: 0.8, scored: 1, errors: 0 }, { metric: 'llm_judge', mean: 0.75, min: 0.75, max: 0.75, scored: 1, errors: 0 }],
  latency: { mean_ms: 120, p50_ms: 120, p95_ms: 120 }, tokens: { input_total: 10, output_total: 20, input_mean: 10, output_mean: 20 }, cost: { total_usd: '0.0001', mean_usd: '0.0001', known_cost_results: 1 },
}

const activity = [
  { id: 'a2', occurred_at: '2026-12-08T10:00:31Z', event_type: 'experiment', action: 'completed', severity: 'info', resource_type: 'experiment', resource_id: ids.experiment, project_id: ids.project, experiment_id: ids.experiment, message: 'Experiment "Networking Benchmark" completed: 1 succeeded, 0 failed', details: { jobs: { succeeded: 1 } } },
  { id: 'a1', occurred_at: '2026-12-08T10:00:01Z', event_type: 'worker', action: 'lease_expired_requeued', severity: 'warning', resource_type: 'job', resource_id: ids.job, project_id: ids.project, experiment_id: ids.experiment, message: 'Worker lease expired; job requeued', details: null },
  { id: 'a0', occurred_at: '2026-12-08T09:59:00Z', event_type: 'project', action: 'created', severity: 'info', resource_type: 'project', resource_id: ids.project, project_id: ids.project, experiment_id: null, message: 'Project "Networking Evaluation" created', details: null },
]

const baselines: { project_id: string; experiment_id: string; set_at: string }[] = []
const gates = [{ id: 'g1', project_id: ids.project, name: 'Correctness floor', metric: 'correctness_min', threshold: 0.8, enabled: true, created_at: T, updated_at: T }]
const regression = (baseline: string, candidate: string) => ({
  baseline_id: baseline, candidate_id: candidate, compatible: true, issues: [],
  deltas: [
    { metric: 'correctness', baseline: 0.9, candidate: 0.75, delta_points: -15, delta_relative_pct: -16.6667, severity: 'critical' },
    { metric: 'pass_rate', baseline: 1, candidate: 0.5, delta_points: -50, delta_relative_pct: -50, severity: 'critical' },
    { metric: 'token_f1', baseline: 0.8, candidate: 0.8, delta_points: 0, delta_relative_pct: 0, severity: 'none' },
    { metric: 'llm_judge', baseline: 0.9, candidate: 0.75, delta_points: -15, delta_relative_pct: -16.6667, severity: 'critical' },
  ],
  newly_failed: [{ test_case_id: ids.case, llm_model_id: ids.model, position: 1, input: 'What is TCP?', baseline_score: 1, candidate_score: 0 }],
  improved: [], category_deltas: [{ category: 'Networking', baseline: 0.9, candidate: 0.75, delta_points: -15 }],
  gate_check: { experiment_id: candidate, baseline_experiment_id: baseline, passed: false, results: [] },
})

export interface Call { method: string; path: string; body?: unknown; headers?: Record<string, string> }

export function installFakeBackend() {
  const db = seed()
  const calls: Call[] = []
  let nextId = 100

  const handle = async (method: string, url: URL, body: unknown, init?: RequestInit) => {
    const p = url.pathname.replace(/^\/api\/v1/, '')
    const ok = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json' } })
    const notFound = () => ok({ error: { code: 'RESOURCE_NOT_FOUND', message: 'Not found' } }, 404)
    let m: RegExpMatchArray | null

    if (method === 'GET' && p === '/projects') return ok(page(db.projects, url))
    if (method === 'POST' && p === '/projects') { const x = { id: `p${nextId++}`, ...(body as object), description: (body as { description?: string }).description ?? null, created_at: T, updated_at: T }; db.projects.push(x as never); return ok(x, 201) }
    if ((m = p.match(/^\/projects\/([^/]+)$/))) { const x = db.projects.find((y) => y.id === m![1]); return x ? ok(x) : notFound() }
    if (method === 'GET' && (m = p.match(/^\/projects\/([^/]+)\/datasets$/))) return ok(page(db.datasets.filter((d) => d.project_id === m![1]), url))
    if (method === 'POST' && (m = p.match(/^\/projects\/([^/]+)\/datasets$/))) { const x = { id: `d${nextId++}`, project_id: m[1], name: (body as { name: string }).name, description: null, created_at: T, updated_at: T }; db.datasets.push(x); return ok(x, 201) }
    if (method === 'GET' && (m = p.match(/^\/projects\/([^/]+)\/experiments$/))) return ok(page(db.experiments.filter((e) => e.project_id === m![1]).map((e) => ({ ...e, models: undefined })), url))
    if (method === 'POST' && (m = p.match(/^\/projects\/([^/]+)\/experiments$/))) {
      const b = body as { name: string; dataset_version_id: string; metrics: string[]; models: { llm_model_id: string }[] }
      const id = `e${nextId++}`
      const x = { ...db.experiments[0], id, name: b.name, status: 'draft', metrics: b.metrics, dataset_version_id: b.dataset_version_id, started_at: null, completed_at: null, judge_llm_model_id: null, models: b.models.map((s, i) => ({ ...db.experiments[0].models[0], id: `s${nextId + i}`, experiment_id: id, llm_model_id: s.llm_model_id })) }
      db.experiments.push(x as never); return ok(x, 201)
    }
    if ((m = p.match(/^\/datasets\/([^/]+)$/))) {
      if (method === 'DELETE') { db.datasets = db.datasets.filter((d) => d.id !== m![1]); return new Response(null, { status: 204 }) }
      const x = db.datasets.find((d) => d.id === m![1]); return x ? ok(x) : notFound()
    }
    if (method === 'GET' && (m = p.match(/^\/datasets\/([^/]+)\/versions$/))) return ok(page(db.versions.filter((v) => v.dataset_id === m![1]), url))
    if (method === 'POST' && (m = p.match(/^\/datasets\/([^/]+)\/versions$/))) {
      const file = (body as FormData).get('file') as File
      const cases = JSON.parse(await file.text()) as unknown[]
      if (!cases.length) return ok({ error: { code: 'DATASET_VALIDATION_ERROR', message: 'Dataset is empty' } }, 422)
      const x = { id: `v${nextId++}`, dataset_id: m[1], version_number: db.versions.filter((v) => v.dataset_id === m![1]).length + 1, source_format: 'json', checksum: 'b'.repeat(64), test_case_count: cases.length, notes: ((body as FormData).get('notes') as string) ?? null, created_at: T }
      db.versions.push(x as never); return ok(x, 201)
    }
    if ((m = p.match(/^\/datasets\/([^/]+)\/versions\/([^/]+)\/test-cases$/))) return ok(page(db.cases.filter((c) => c.dataset_version_id === m![2]), url))
    if (method === 'GET' && p === '/datasets') return ok(page(db.datasets.map((d) => {
      const versions = db.versions.filter((v) => v.dataset_id === d.id).sort((a, b) => b.version_number - a.version_number)
      return { ...d, version_count: versions.length, latest_version_id: versions[0]?.id ?? null, latest_version_number: versions[0]?.version_number ?? null, latest_source_format: versions[0]?.source_format ?? null, latest_test_case_count: versions[0]?.test_case_count ?? null }
    }), url))
    if (method === 'GET' && p === '/experiments') return ok(page(db.experiments.map((e) => {
      const version = db.versions.find((v) => v.id === e.dataset_version_id)!
      const done = e.status === 'completed'
      return { ...e, dataset_id: version.dataset_id, dataset_version_number: version.version_number, progress: { total_jobs: 1, finished: done ? 1 : 0, failed: 0, progress_percent: done ? 100 : 0 } }
    }), url))
    if (method === 'GET' && p === '/models') return ok(page(db.models, url))
    if (method === 'POST' && p === '/models') { const b = body as Record<string, unknown>; const x = { ...db.models[0], ...b, id: `m${nextId++}` }; db.models.push(x as never); return ok(x, 201) }
    if ((m = p.match(/^\/models\/([^/]+)\/deactivate$/))) { const x = db.models.find((y) => y.id === m![1])!; x.is_active = false; return ok(x) }
    if ((m = p.match(/^\/models\/([^/]+)\/test$/))) return m[1] === ids.judge ? ok({ detail: 'Model provider is unavailable' }, 503) : ok({ text: 'OK', latency_ms: 42.4 })
    if ((m = p.match(/^\/experiments\/([^/]+)$/))) {
      const x = db.experiments.find((e) => e.id === m![1]); if (!x) return notFound()
      if (method === 'DELETE') return new Response(null, { status: 204 })
      return ok(x)
    }
    if (p === '/auth/me') {
      const auth = (init?.headers as Record<string, string> | undefined)?.Authorization
      return auth === 'Bearer eg_valid' ? ok({ key_id: 'k1', name: 'Team key', role: 'write', project_id: ids.project }) : ok({ error: { code: 'AUTHENTICATION_REQUIRED', message: 'A valid API key is required' } }, 401)
    }
    if (method === 'GET' && p === '/baselines') return ok(baselines)
    if (method === 'PUT' && (m = p.match(/^\/projects\/([^/]+)\/baseline$/))) { const b = { project_id: m[1], experiment_id: (body as { experiment_id: string }).experiment_id, set_at: T }; baselines.splice(0, baselines.length, b); return ok(b) }
    if (method === 'GET' && p === '/regressions/compare') return ok(regression(url.searchParams.get('baseline_id')!, url.searchParams.get('candidate_id')!))
    if (method === 'GET' && p === '/quality-gates') return ok({ items: gates })
    if (method === 'POST' && (m = p.match(/^\/projects\/([^/]+)\/quality-gates$/))) { const g = { id: `g${nextId++}`, project_id: m[1], ...(body as object), enabled: true, created_at: T, updated_at: T }; gates.push(g as never); return ok(g, 201) }
    if ((m = p.match(/^\/quality-gates\/([^/]+)$/))) {
      const g = gates.find((x) => x.id === m![1]); if (!g) return notFound()
      if (method === 'DELETE') { gates.splice(gates.indexOf(g), 1); return new Response(null, { status: 204 }) }
      Object.assign(g, body); return ok(g)
    }
    if ((m = p.match(/^\/experiments\/([^/]+)\/gate-check$/))) return ok({ experiment_id: m[1], baseline_experiment_id: null, passed: false, results: [
      { gate_id: 'g1', name: 'Correctness floor', metric: 'correctness_min', threshold: 0.8, actual: 0.75, status: 'failed', reason: '0.75 < 0.8' },
      { gate_id: 'g2', name: 'Budget', metric: 'cost_max_usd', threshold: 1, actual: null, status: 'skipped', reason: 'Cost is unknown' },
    ] })
    if (method === 'GET' && p === '/activity') return ok(page(activity, url))
    if ((m = p.match(/^\/experiments\/([^/]+)\/activity$/))) return ok(page(activity.filter((a) => a.experiment_id === m![1]), url))
    if ((m = p.match(/^\/experiments\/([^/]+)\/rerun$/))) {
      const src = db.experiments.find((e) => e.id === m![1])!
      const x = { ...src, id: `e${nextId++}`, name: `${src.name} (rerun)`, status: 'draft', started_at: null, completed_at: null, parent_experiment_id: src.id }
      db.experiments.push(x as never); return ok(x, 201)
    }
    if ((m = p.match(/^\/experiments\/([^/]+)\/submit$/))) { const x = db.experiments.find((e) => e.id === m![1])!; x.status = 'queued'; return ok(x) }
    if ((m = p.match(/^\/experiments\/([^/]+)\/cancel$/))) { const x = db.experiments.find((e) => e.id === m![1])!; x.status = 'cancelled'; return ok(x) }
    if ((m = p.match(/^\/experiments\/([^/]+)\/progress$/))) { const x = db.experiments.find((e) => e.id === m![1])!; const doneE = x.status === 'completed'; return ok({ experiment_id: x.id, experiment_status: x.status, total_jobs: 1, queued: doneE ? 0 : 1, running: 0, succeeded: doneE ? 1 : 0, failed: 0, cancelled: 0, finished: doneE ? 1 : 0, progress_percent: doneE ? 100 : 0 }) }
    if ((m = p.match(/^\/experiments\/([^/]+)\/summary$/))) return ok({ experiment_id: m[1], experiment_status: 'completed', is_final: true, primary_metric: 'token_f1', selected_metrics: ['token_f1', 'llm_judge'], overall: aggregate, models: [{ ...aggregate, experiment_model_id: ids.snapshot, model_name: 'Local Qwen', provider: 'ollama', model_identifier: 'qwen2.5:7b', rank: 1 }] })
    if ((m = p.match(/^\/experiments\/([^/]+)\/jobs$/))) return ok(page([{ id: ids.job, experiment_model_id: ids.snapshot, test_case_id: ids.case, status: 'succeeded', attempt_count: 2, max_attempts: 3, worker_id: null, last_error_code: 'LLMTimeoutError', updated_at: T, completed_at: '2026-12-08T10:00:20Z' }].filter((j) => !url.searchParams.get('status') || j.status === url.searchParams.get('status')), url))
    if ((m = p.match(/^\/experiments\/([^/]+)\/results$/))) return ok(page([{ job_id: ids.job, job_status: 'succeeded', attempt_count: 1, last_error_code: null, experiment_model_id: ids.snapshot, model_name: 'Local Qwen', provider: 'ollama', model_identifier: 'qwen2.5:7b', test_case_id: ids.case, test_case_position: 1, input: 'What is TCP?', expected_output: 'Transmission Control Protocol', response_text: 'TCP is the Transmission Control Protocol', finish_reason: 'stop', input_tokens: 10, output_tokens: 20, latency_ms: 120, cost_usd: '0.0001', scores: { token_f1: { score: 0.8, error_code: null, details: null }, llm_judge: { score: 0.75, error_code: null, details: { reason: 'Mostly correct' } } } }], url))
    return ok({ error: { code: 'RESOURCE_NOT_FOUND', message: `No fake route for ${method} ${p}` } }, 404)
  }

  const fetchStub = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input))
    const method = (init?.method ?? 'GET').toUpperCase()
    const body = init?.body instanceof FormData ? init.body : init?.body ? JSON.parse(String(init.body)) : undefined
    calls.push({ method, path: url.pathname.replace(/^\/api\/v1/, '') + url.search, body, headers: { ...(init?.headers as Record<string, string> | undefined) } })
    return handle(method, url, body, init)
  })
  vi.stubGlobal('fetch', fetchStub)
  return { db, calls }
}
