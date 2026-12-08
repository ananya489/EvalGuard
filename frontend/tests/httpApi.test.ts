import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { gateCheck, httpApi } from '@/services/api/httpApi'
import { ApiError, getApiKey, parseErrorBody, request, setApiKey } from '@/services/api/client'
import { casesToJsonFile, mapModel, mapStatus, mapSummary, toBackendMetrics, toUiMetric } from '@/services/api/backend'
import { ids, installFakeBackend } from './fakeBackend'

let backend: ReturnType<typeof installFakeBackend>
beforeEach(() => { backend = installFakeBackend() })
afterEach(() => { vi.unstubAllGlobals() })

describe('mapping helpers', () => {
  it('maps metrics both ways and skips operational metrics', () => {
    expect(toBackendMetrics(['correctness', 'f1', 'precision', 'latency', 'cost'])).toEqual({ metrics: ['llm_judge', 'token_f1'], unsupported: [] })
    expect(toBackendMetrics(['relevance', 'exact_match']).unsupported).toEqual(['relevance'])
    expect(toUiMetric('llm_judge')).toBe('correctness')
    expect(toUiMetric('token_f1')).toBe('f1')
  })
  it('maps statuses and models without exposing secrets', () => {
    expect(mapStatus('draft')).toBe('created')
    expect(mapStatus('running')).toBe('running')
    const groq = mapModel({ id: 'x', name: 'G', provider: 'groq', model_identifier: 'llama', description: null, default_temperature: 0, default_max_tokens: 10, timeout_seconds: 5, input_cost_per_million: null, output_cost_per_million: null, is_active: false, created_at: '', updated_at: '' })
    expect(groq).toMatchObject({ displayName: 'G (inactive)', execution: 'cloud', credentialRef: 'GROQ_API_KEY', modelId: 'llama' })
  })
  it('uses the judge score as correctness and marks unavailable metrics', () => {
    const agg = { jobs: { total: 2, queued: 0, running: 0, succeeded: 1, failed: 1, cancelled: 0 }, results: 1, metrics: [{ metric: 'token_f1' as const, mean: 0.4, min: 0.4, max: 0.4, scored: 1, errors: 0 }, { metric: 'llm_judge' as const, mean: 0.9, min: 0.9, max: 0.9, scored: 1, errors: 0 }], latency: { mean_ms: 50, p50_ms: 50, p95_ms: 50 }, tokens: { input_total: 3, output_total: 4 }, cost: { total_usd: null } }
    const s = mapSummary({ experiment_id: 'e', is_final: true, primary_metric: 'token_f1', overall: agg, models: [{ ...agg, experiment_model_id: 's', rank: 1 }] }, [{ id: 's', experiment_id: 'e', llm_model_id: 'm', model_name: 'M', provider: 'ollama', model_identifier: 'x', temperature: 0, max_tokens: 1, timeout_seconds: 1 }])
    expect(s.correctness).toBe(0.9)
    expect(s.errorRate).toBe(0.5)
    expect(s.tokens).toBe(7)
    expect(s.costUsd).toBe(0)
    expect(Number.isNaN(s.passRate)).toBe(true)
    expect(s.byModel[0].modelId).toBe('m')
    expect(Number.isNaN(s.byModel[0].relevance)).toBe(true)
  })
  it('serializes cases in the backend JSON dataset format', () => {
    expect(JSON.parse(casesToJsonFile([{ id: 'x', input: 'Q', expected_output: 'A', category: 'Net' }]))).toEqual([{ input: 'Q', expected_output: 'A', category: 'Net' }])
  })
  it('parses backend error envelopes', () => {
    expect(parseErrorBody(409, JSON.stringify({ error: { code: 'RESOURCE_CONFLICT', message: 'Only draft experiments can be submitted' } }), 'x')).toMatchObject({ status: 409, code: 'RESOURCE_CONFLICT', message: 'Only draft experiments can be submitted' })
    expect(parseErrorBody(422, JSON.stringify({ error: { code: 'VALIDATION_ERROR', message: 'Request validation failed', details: [{ field: 'body.name', message: 'too short' }] } }), 'x').message).toBe('Request validation failed: name – too short')
    expect(parseErrorBody(503, JSON.stringify({ detail: 'Model provider is unavailable' }), 'x').message).toBe('Model provider is unavailable')
    expect(parseErrorBody(500, 'plain', 'x').message).toBe('plain')
  })
})

describe('httpApi against a fake backend', () => {
  it('lists projects and follows pagination', async () => {
    for (let i = 0; i < 150; i++) backend.db.projects.push({ ...backend.db.projects[0], id: `extra${i}` })
    const projects = await httpApi.projects.list()
    expect(projects).toHaveLength(151)
    expect(backend.calls.filter((c) => c.path.startsWith('/projects?'))).toHaveLength(2)
    expect(projects[0]).toMatchObject({ name: 'Networking Evaluation', description: '', status: 'active' })
  })
  it('lists datasets and experiments with one request each (plus summaries)', async () => {
    await httpApi.datasets.list()
    await httpApi.experiments.list()
    const paths = backend.calls.map((c) => c.path.split('?')[0])
    expect(paths).toEqual(['/datasets', '/experiments', `/experiments/${ids.experiment}/summary`])
  })
  it('derives dataset format and current version from versions', async () => {
    const [d] = await httpApi.datasets.list()
    expect(d).toMatchObject({ id: ids.dataset, format: 'csv', currentVersion: 1 })
    expect(await httpApi.datasets.cases(ids.dataset, 1)).toEqual([{ id: ids.case, input: 'What is TCP?', expected_output: 'Transmission Control Protocol', context: undefined, category: 'Networking', metadata: undefined }])
  })
  it('creates a dataset and uploads its first version as a JSON file', async () => {
    const d = await httpApi.datasets.create({ projectId: ids.project, name: 'New', format: 'csv', cases: [{ id: 't', input: 'Q', expected_output: 'A' }], totalRecords: 1, note: 'first' })
    expect(d.currentVersion).toBe(1)
    const uploadCall = backend.calls.find((c) => c.method === 'POST' && c.path.endsWith('/versions'))!
    expect((uploadCall.body as FormData).get('notes')).toBe('first')
  })
  it('removes the dataset again when the upload is rejected', async () => {
    await expect(httpApi.datasets.create({ projectId: ids.project, name: 'Empty', format: 'json', cases: [], totalRecords: 0 })).rejects.toThrow('Dataset is empty')
    expect(backend.calls.some((c) => c.method === 'DELETE' && c.path.startsWith('/datasets/'))).toBe(true)
    expect(backend.db.datasets.map((d) => d.name)).not.toContain('Empty')
  })
  it('rejects providers the backend does not support', async () => {
    await expect(httpApi.models.create({ displayName: 'X', provider: 'custom-http', modelId: 'x', baseUrl: '', credentialRef: '', execution: 'cloud', temperature: 0, maxOutputTokens: 10, timeoutSec: 10 })).rejects.toBeInstanceOf(ApiError)
  })
  it('creates models with backend field names and caps the timeout', async () => {
    await httpApi.models.create({ displayName: 'Llama', provider: 'groq', modelId: 'llama', baseUrl: '', credentialRef: '', execution: 'cloud', temperature: 0.2, maxOutputTokens: 256, timeoutSec: 9000 })
    expect(backend.calls.find((c) => c.method === 'POST' && c.path === '/models')!.body).toEqual({ name: 'Llama', default_temperature: 0.2, default_max_tokens: 256, timeout_seconds: 600, provider: 'groq', model_identifier: 'llama', is_active: true })
  })
  it('reports connection test success and failure', async () => {
    expect(await httpApi.models.testConnection(ids.model)).toEqual({ ok: true, latencyMs: 42, message: 'Model responded in 42 ms' })
    expect(await httpApi.models.testConnection(ids.judge)).toMatchObject({ ok: false, message: 'Model provider is unavailable' })
  })
  it('removing a model deactivates it', async () => {
    await httpApi.models.remove(ids.model)
    expect(backend.calls[backend.calls.length - 1]).toMatchObject({ method: 'POST', path: `/models/${ids.model}/deactivate` })
  })
  it('maps a completed experiment with its summary', async () => {
    const e = await httpApi.experiments.get(ids.experiment)
    expect(e).toMatchObject({ status: 'completed', datasetId: ids.dataset, datasetVersion: 1, modelIds: [ids.model], progress: 1, simulated: false, durationSec: 30, metrics: ['f1', 'correctness'] })
    expect(e.settings?.judgeModelId).toBe(ids.judge)
    expect(e.summary?.correctness).toBe(0.75)
    expect(e.avgScore).toBe(0.75)
  })
  it('creates an experiment with mapped metrics, then submits it', async () => {
    const e = await httpApi.experiments.create({ name: 'Run', projectId: ids.project, datasetId: ids.dataset, datasetVersion: 1, modelIds: [ids.model], caseIds: [], metrics: ['correctness', 'f1', 'latency'], thresholds: {}, settings: { concurrency: 4, maxRetries: 2, timeoutSec: 30, judgeModelId: ids.judge } })
    const post = backend.calls.find((c) => c.method === 'POST' && c.path.endsWith('/experiments'))!
    expect(post.body).toEqual({ name: 'Run', dataset_version_id: ids.version, metrics: ['llm_judge', 'token_f1'], models: [{ llm_model_id: ids.model, timeout_seconds: 30 }], judge_model_id: ids.judge })
    expect(backend.calls.some((c) => c.path === `/experiments/${e.id}/submit`)).toBe(true)
    expect(e.status).toBe('queued')
  })
  it('refuses metrics the backend cannot score', async () => {
    await expect(httpApi.experiments.create({ name: 'Run', projectId: ids.project, datasetId: ids.dataset, datasetVersion: 1, modelIds: [ids.model], caseIds: [], metrics: ['relevance'], thresholds: {}, settings: { concurrency: 1, maxRetries: 1, timeoutSec: 10 } })).rejects.toThrow('relevance')
    expect(backend.calls.some((c) => c.method === 'POST')).toBe(false)
  })
  it('maps results, logs and cases for an experiment', async () => {
    const [r] = await httpApi.experiments.results(ids.experiment)
    expect(r).toMatchObject({ modelId: ids.model, generatedAnswer: 'TCP is the Transmission Control Protocol', judgeExplanation: 'Mostly correct', passed: true, tokens: 30, latencyMs: 120 })
    expect(r.scores.map((s) => s.metric)).toEqual(['f1', 'correctness'])
    const logs = await httpApi.experiments.logs(ids.experiment)
    expect(logs.map((l) => l.level)).toEqual(['WARN', 'WARN', 'INFO'])
    expect(logs[1].message).toContain('Local Qwen')
    expect(logs[2].message).toContain('completed')
    expect(await httpApi.experiments.cases(ids.experiment)).toHaveLength(1)
  })
  it('turns unreachable backends into a readable error', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))))
    await expect(httpApi.projects.list()).rejects.toThrow('Is the backend running?')
  })
  it('sets and lists baselines', async () => {
    await httpApi.projects.setBaseline(ids.project, ids.experiment)
    expect(backend.calls[backend.calls.length - 1]).toMatchObject({ method: 'PUT', path: `/projects/${ids.project}/baseline`, body: { experiment_id: ids.experiment } })
    expect(await httpApi.regressions.baselines()).toEqual([{ projectId: ids.project, experimentId: ids.experiment, setAt: '2026-12-08T10:00:00Z' }])
  })
  it('maps a regression comparison', async () => {
    const r = await httpApi.regressions.compare('b1', 'c1')
    expect(r).toMatchObject({ id: 'b1:c1', compatible: true, gatePassed: false, newlyFailed: [ids.case], improved: [], issues: [] })
    // The judge delta is shown once, as correctness; token_f1 becomes the UI's f1.
    expect(r.deltas.map((d) => d.metric)).toEqual(['correctness', 'pass_rate', 'f1'])
    expect(r.deltas[0]).toMatchObject({ baseline: 0.9, candidate: 0.75, deltaPoints: -15, severity: 'critical' })
    expect(r.categoryDeltas).toEqual([{ category: 'Networking', baseline: 0.9, candidate: 0.75, deltaPoints: -15 }])
  })
  it('manages quality gates through the backend', async () => {
    expect(await httpApi.qualityGates.list()).toEqual([{ id: 'g1', projectId: ids.project, name: 'Correctness floor', metric: 'correctness_min', threshold: 0.8, enabled: true }])
    const g = await httpApi.qualityGates.create({ projectId: ids.project, name: 'Budget', metric: 'cost_max_usd', threshold: 2, enabled: true })
    expect(backend.calls.find((c) => c.method === 'POST')).toMatchObject({ path: `/projects/${ids.project}/quality-gates`, body: { name: 'Budget', metric: 'cost_max_usd', threshold: 2, enabled: true } })
    expect((await httpApi.qualityGates.update(g.id, { enabled: false })).enabled).toBe(false)
    await httpApi.qualityGates.remove(g.id)
    expect(await httpApi.qualityGates.list()).toHaveLength(1)
  })
  it('maps server-side gate checks, marking skipped rules', async () => {
    const results = await gateCheck(ids.experiment, ids.project)
    expect(results.map((r) => [r.gate.name, r.passed, r.reason])).toEqual([
      ['Correctness floor', false, '0.75 < 0.8'],
      ['Budget', true, 'Skipped: Cost is unknown'],
    ])
  })
  it('retry reruns the experiment and submits the new one', async () => {
    const e = await httpApi.experiments.retry(ids.experiment)
    expect(e.id).not.toBe(ids.experiment)
    expect(e.name).toBe('Networking Benchmark (rerun)')
    const paths = backend.calls.filter((c) => c.method === 'POST').map((c) => c.path)
    expect(paths).toEqual([`/experiments/${ids.experiment}/rerun`, `/experiments/${e.id}/submit`])
  })
  it('maps the activity feed from the backend', async () => {
    const events = await httpApi.activity.list()
    expect(events[0]).toMatchObject({ id: 'a2', type: 'experiment', severity: 'info', resource: `experiment:${ids.experiment.slice(0, 8)}` })
    expect(events[1]).toMatchObject({ type: 'worker', severity: 'warning', description: 'Worker lease expired; job requeued' })
    expect(events[0].details).toMatchObject({ action: 'completed', jobs: { succeeded: 1 } })
  })
})

describe('API key handling', () => {
  afterEach(() => { setApiKey('') })
  it('sends the saved key as a bearer token, including uploads', async () => {
    setApiKey('eg_valid')
    expect(getApiKey()).toBe('eg_valid')
    await httpApi.projects.list()
    await httpApi.datasets.addVersion(ids.dataset, { cases: [{ id: 't', input: 'Q', expected_output: 'A' }], totalRecords: 1 })
    expect(backend.calls.every((c) => c.headers?.Authorization === 'Bearer eg_valid')).toBe(true)
  })
  it('sends no Authorization header without a key', async () => {
    await httpApi.projects.list()
    expect(backend.calls[0].headers?.Authorization).toBeUndefined()
  })
  it('explains how to fix a 401', async () => {
    setApiKey('eg_wrong')
    await expect(request('/auth/me')).rejects.toThrow('A valid API key is required. Add a valid API key in Settings.')
  })
})
