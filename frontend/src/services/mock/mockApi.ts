import type { Api, RegressionDetail } from '../api/types'
import type { ActivityEvent, EvaluationResult, Experiment, LogLine, ModelConfig, Project, TestCase } from '@/types'
import { baseCases } from '@/mocks/cases'
import { generateResults } from '@/mocks/results'
import { rng } from '@/mocks/rng'
import { categoryScores, summarize } from '@/lib/stats'
import { computeDelta, diffCases } from '@/lib/regression'
import { uid } from '@/utils/format'
import { delay, getDb, saveDb } from './db'

const clone = <T,>(x: T): T => structuredClone(x)
const notFound = (what: string) => new Error(`${what} not found`)
const MAX_STORED_CASES = 500

function versionCases(datasetId: string, version: number): TestCase[] {
  const db = getDb()
  const stored = db.userCases[`${datasetId}@${version}`]
  if (stored) return stored
  const v = db.versions.find((x) => x.datasetId === datasetId && x.version === version)
  const cases = baseCases(datasetId, v?.testCaseCount ?? 12)
  return version === 3 ? cases.map((c) => ({ ...c, expected_output: `${c.expected_output} (revised)` })) : cases
}
const resultsCache = new Map<string, EvaluationResult[]>()
function resultsFor(e: Experiment): EvaluationResult[] {
  const key = `${e.id}:${e.status}:${e.progress}:${e.testCaseCount}`
  let r = resultsCache.get(key)
  if (!r) { r = generateResults(e, versionCases(e.datasetId, e.datasetVersion)); resultsCache.set(key, r) }
  return r
}
function withDerived(e: Experiment): Experiment {
  const db = getDb()
  if (e.progress <= 0 && e.status !== 'completed') return { ...e }
  const summary = summarize(resultsFor(e), e.modelIds, db.models)
  const jobs = e.testCaseCount * e.modelIds.length
  return { ...e, summary, avgScore: summary.correctness, durationSec: e.status === 'queued' || e.status === 'created' ? undefined : Math.round(jobs * e.progress * 1.4 + 20) }
}
function log(type: ActivityEvent['type'], severity: ActivityEvent['severity'], resource: string, description: string) {
  const db = getDb()
  db.activity.unshift({ id: uid('evt'), timestamp: new Date().toISOString(), type, severity, resource, description })
}
function mutate<T>(fn: () => T): Promise<T> { const v = fn(); saveDb(); return delay(clone(v)) }

export const mockApi: Api = {
  projects: {
    list: () => { const db = getDb(); return delay(db.projects.map((p) => projectView(p))) },
    get: (id) => { const p = getDb().projects.find((x) => x.id === id); return p ? delay(projectView(p)) : Promise.reject(notFound('Project')) },
    create: (p) => mutate(() => { const n: Project = { ...p, id: uid('prj'), createdAt: new Date().toISOString() }; getDb().projects.push(n); log('experiment', 'info', n.id, `Project "${n.name}" created`); return n }),
    update: (id, patch) => mutate(() => { const p = getDb().projects.find((x) => x.id === id); if (!p) throw notFound('Project'); Object.assign(p, patch); return p }),
    remove: (id) => mutate(() => { const db = getDb(); db.projects = db.projects.filter((p) => p.id !== id); db.datasets = db.datasets.filter((d) => d.projectId !== id); db.experiments = db.experiments.filter((e) => e.projectId !== id); db.gates = db.gates.filter((g) => g.projectId !== id); db.baselines = db.baselines.filter((b) => b.projectId !== id) }),
    setBaseline: (projectId, experimentId) => mutate(() => { const db = getDb(); db.baselines = db.baselines.filter((b) => b.projectId !== projectId); db.baselines.push({ projectId, experimentId, setAt: new Date().toISOString() }); log('evaluation', 'info', experimentId, 'Baseline experiment updated') }),
  },
  datasets: {
    list: () => delay(clone(getDb().datasets)),
    get: (id) => { const d = getDb().datasets.find((x) => x.id === id); return d ? delay(clone(d)) : Promise.reject(notFound('Dataset')) },
    versions: (id) => delay(clone(getDb().versions.filter((v) => v.datasetId === id).sort((a, b) => b.version - a.version))),
    cases: (id, v) => delay(clone(versionCases(id, v))),
    create: (i) => mutate(() => {
      const db = getDb(), now = new Date().toISOString(), id = uid('ds')
      const d = { id, projectId: i.projectId, name: i.name, format: i.format, currentVersion: 1, validation: i.cases.length === i.totalRecords ? ('valid' as const) : ('warnings' as const), createdAt: now, updatedAt: now }
      db.datasets.push(d); db.versions.push({ id: `${id}_v1`, datasetId: id, version: 1, testCaseCount: i.cases.length, createdAt: now, note: i.note ?? 'Initial upload' })
      db.userCases[`${id}@1`] = i.cases.slice(0, MAX_STORED_CASES); log('dataset', 'info', id, `Dataset "${i.name}" uploaded (v1, ${i.cases.length} cases)`); return d
    }),
    addVersion: (id, i) => mutate(() => {
      const db = getDb(), d = db.datasets.find((x) => x.id === id); if (!d) throw notFound('Dataset')
      const version = d.currentVersion + 1, now = new Date().toISOString()
      const v = { id: `${id}_v${version}`, datasetId: id, version, testCaseCount: i.cases.length, createdAt: now, note: i.note }
      db.versions.push(v); db.userCases[`${id}@${version}`] = i.cases.slice(0, MAX_STORED_CASES); d.currentVersion = version; d.updatedAt = now
      log('dataset', 'info', id, `New version v${version} saved for "${d.name}" (${i.cases.length} cases)`); return v
    }),
  },
  models: {
    list: () => delay(clone(getDb().models)),
    create: (i) => mutate(() => { const m: ModelConfig = { ...i, id: uid('mdl'), status: 'untested' }; getDb().models.push(m); log('model', 'info', m.id, `Model configuration "${m.displayName}" created`); return m }),
    update: (id, patch) => mutate(() => { const m = getDb().models.find((x) => x.id === id); if (!m) throw notFound('Model'); Object.assign(m, patch); log('model', 'info', id, `Model configuration "${m.displayName}" updated`); return m }),
    remove: (id) => mutate(() => { const db = getDb(); const m = db.models.find((x) => x.id === id); db.models = db.models.filter((x) => x.id !== id); if (m) log('model', 'warning', id, `Model configuration "${m.displayName}" deleted`) }),
    testConnection: async (id) => {
      const m = getDb().models.find((x) => x.id === id); if (!m) throw notFound('Model')
      const r = rng(`${id}:${m.modelId}`); const ok = m.provider !== 'custom-http' && !m.baseUrl.includes('localhost:1') && (m.provider !== 'ollama' || r() > 0.5)
      const latencyMs = Math.round(150 + r() * 500)
      m.status = ok ? 'connected' : 'failed'; saveDb(); log('model', ok ? 'info' : 'warning', id, `Simulated connection test ${ok ? 'succeeded' : 'failed'} for "${m.displayName}"`)
      return delay({ ok, latencyMs, message: ok ? 'Simulated: endpoint responded (no real request was made).' : 'Simulated: connection refused (no real request was made).' }, 700)
    },
  },
  experiments: {
    list: () => delay(getDb().experiments.map(withDerived).sort((a, b) => b.createdAt.localeCompare(a.createdAt))),
    get: (id) => { const e = getDb().experiments.find((x) => x.id === id); return e ? delay(withDerived(e)) : Promise.reject(notFound('Experiment')) },
    create: (i) => mutate(() => {
      const e: Experiment = { id: uid('exp'), name: i.name, description: i.description, projectId: i.projectId, datasetId: i.datasetId, datasetVersion: i.datasetVersion, modelIds: i.modelIds, caseIds: i.caseIds, testCaseCount: i.caseIds.length, progress: 0, status: 'queued', createdAt: new Date().toISOString(), simulated: true, metrics: i.metrics, thresholds: i.thresholds, settings: i.settings }
      getDb().experiments.push(e); log('experiment', 'info', e.id, `Experiment "${e.name}" created`); return e
    }),
    update: (id, patch) => mutate(() => {
      const db = getDb(), e = db.experiments.find((x) => x.id === id); if (!e) throw notFound('Experiment')
      const prev = e.status; Object.assign(e, patch)
      if (prev !== e.status && (e.status === 'completed' || e.status === 'partially_completed')) log('evaluation', e.status === 'completed' ? 'info' : 'warning', id, `Experiment "${e.name}" ${e.status.replace('_', ' ')}`)
      return withDerived(e)
    }),
    cancel: (id) => mutate(() => { const e = getDb().experiments.find((x) => x.id === id); if (!e) throw notFound('Experiment'); e.status = 'cancelled'; log('experiment', 'warning', id, `Experiment "${e.name}" cancelled`); return e }),
    retry: (id) => mutate(() => { const e = getDb().experiments.find((x) => x.id === id); if (!e) throw notFound('Experiment'); e.status = 'queued'; e.progress = Math.min(e.progress, 0.99); log('worker', 'info', id, `Retry requested for "${e.name}"`); return e }),
    remove: (id) => mutate(() => { const db = getDb(); db.experiments = db.experiments.filter((e) => e.id !== id); db.baselines = db.baselines.filter((b) => b.experimentId !== id) }),
    results: (id) => { const e = getDb().experiments.find((x) => x.id === id); return e ? delay(resultsFor(e)) : Promise.reject(notFound('Experiment')) },
    cases: (id) => { const e = getDb().experiments.find((x) => x.id === id); if (!e) return Promise.reject(notFound('Experiment')); const all = versionCases(e.datasetId, e.datasetVersion); return delay(e.caseIds ? all.filter((c) => e.caseIds!.includes(c.id)) : all) },
    logs: (id) => { const e = getDb().experiments.find((x) => x.id === id); return e ? delay(logsFor(e)) : Promise.reject(notFound('Experiment')) },
  },
  regressions: {
    baselines: () => delay(clone(getDb().baselines)),
    compare: async (bId, cId) => {
      const db = getDb(), b = db.experiments.find((e) => e.id === bId), c = db.experiments.find((e) => e.id === cId)
      if (!b || !c) throw notFound('Experiment')
      const issues: string[] = []
      if (b.datasetId !== c.datasetId) issues.push('Experiments use different datasets; results are not comparable.')
      else if (b.datasetVersion !== c.datasetVersion) issues.push(`Dataset versions differ (v${b.datasetVersion} vs v${c.datasetVersion}); comparing shared test cases only.`)
      const shared = b.metrics.filter((m) => c.metrics.includes(m))
      if (!shared.includes('correctness')) issues.push('Correctness metric is not selected in both experiments.')
      const br = resultsFor(b), cr = resultsFor(c)
      const bs = summarize(br, b.modelIds, db.models), cs = summarize(cr, c.modelIds, db.models)
      const avg = (rs: EvaluationResult[], m: string) => { const v = rs.filter((r) => !r.error).map((r) => r.scores.find((s) => s.metric === m)?.value).filter((x): x is number => x !== undefined); return v.length ? v.reduce((p, q) => p + q, 0) / v.length : undefined }
      const deltas = [...shared.filter((m) => ['correctness', 'relevance', 'completeness', 'semantic_similarity', 'faithfulness', 'f1'].includes(m)).map((m) => [m, avg(br, m), avg(cr, m)] as const), ['pass_rate', bs.passRate, cs.passRate] as const]
        .filter((x): x is readonly [string, number, number] => x[1] !== undefined && x[2] !== undefined).map(([m, x, y]) => computeDelta(m, x, y))
      const agg = (rs: EvaluationResult[]) => { const m: Record<string, number[]> = {}; rs.forEach((r) => (m[r.testCaseId] ??= []).push(r.passed ? 1 : 0)); return Object.fromEntries(Object.entries(m).map(([k, v]) => [k, v.reduce((p, q) => p + q, 0) / v.length >= 0.5])) }
      const { newlyFailed, improved } = diffCases(agg(br), agg(cr))
      const cases = versionCases(c.datasetId, c.datasetVersion)
      const cb = categoryScores(br, versionCases(b.datasetId, b.datasetVersion)), cc = categoryScores(cr, cases)
      const cats = [...new Set(cc.map((x) => x.category))]
      const mean = (xs: number[]) => xs.reduce((p, q) => p + q, 0) / (xs.length || 1)
      const categoryDeltas = cats.map((category) => { const x = mean(cb.filter((q) => q.category === category).map((q) => q.score)), y = mean(cc.filter((q) => q.category === category).map((q) => q.score)); return { category, baseline: x, candidate: y, deltaPoints: (y - x) * 100 } })
      const corr = deltas.find((d) => d.metric === 'correctness')
      const gates = db.gates.filter((g) => g.projectId === c.projectId && g.enabled && g.metric === 'correctness_drop_max')
      const gatePassed = issues.length === 0 && !gates.some((g) => corr && -corr.deltaPoints > g.threshold)
      const rep: RegressionDetail = { id: `${bId}..${cId}`, baselineId: bId, candidateId: cId, compatible: b.datasetId === c.datasetId && shared.includes('correctness'), deltas, newlyFailed, improved, gatePassed, issues, categoryDeltas }
      return delay(rep, 200)
    },
  },
  qualityGates: {
    list: () => delay(clone(getDb().gates)),
    create: (g) => mutate(() => { const n = { ...g, id: uid('gate') }; getDb().gates.push(n); return n }),
    update: (id, patch) => mutate(() => { const g = getDb().gates.find((x) => x.id === id); if (!g) throw notFound('Quality gate'); Object.assign(g, patch); return g }),
    remove: (id) => mutate(() => { const db = getDb(); db.gates = db.gates.filter((g) => g.id !== id) }),
  },
  activity: { list: () => delay(clone(getDb().activity).sort((a, b) => b.timestamp.localeCompare(a.timestamp))) },
}

function projectView(p: Project): Project {
  const db = getDb()
  const base = db.baselines.find((b) => b.projectId === p.id)
  const be = base && db.experiments.find((e) => e.id === base.experimentId)
  const last = db.experiments.filter((e) => e.projectId === p.id && e.status !== 'queued' && e.status !== 'created').map((e) => e.createdAt).sort().pop()
  return { ...p, baselineExperimentId: base?.experimentId, baselineScore: be ? withDerived(be).avgScore : undefined, lastEvaluationAt: last }
}
function logsFor(e: Experiment): LogLine[] {
  const t0 = new Date(e.createdAt).getTime(), r = rng(`log:${e.id}`), out: LogLine[] = []
  const at = (s: number) => new Date(t0 + s * 1000).toISOString()
  const jobs = e.testCaseCount * e.modelIds.length
  out.push({ ts: at(0), level: 'INFO', message: `Experiment initialized: ${e.name} (simulated)` }, { ts: at(1), level: 'INFO', message: `Dataset version loaded: ${e.datasetId} v${e.datasetVersion}` }, { ts: at(2), level: 'INFO', message: `${jobs} inference tasks queued (${e.testCaseCount} cases x ${e.modelIds.length} models)` })
  const steps = Math.min(14, Math.max(4, Math.floor(jobs * e.progress / 3)))
  for (let i = 0; i < steps; i++) {
    const s = 5 + i * 6
    out.push({ ts: at(s), level: 'INFO', message: `Worker-${(i % e.settings!.concurrency) + 1} claimed evaluation job` }, { ts: at(s + 2), level: 'INFO', message: 'Model response received' })
    if (r() < 0.2) out.push({ ts: at(s + 3), level: 'WARN', message: 'Provider rate limit encountered' }, { ts: at(s + 3), level: 'INFO', message: 'Retry scheduled' })
    out.push({ ts: at(s + 4), level: 'INFO', message: 'Evaluation score calculated' })
  }
  if (e.status === 'failed') out.push({ ts: at(200), level: 'ERROR', message: 'Provider unreachable; maximum retries exhausted. Experiment failed.' })
  if (e.status === 'partially_completed') out.push({ ts: at(200), level: 'ERROR', message: 'Some jobs failed after maximum retries' })
  if (e.status === 'completed' || e.status === 'partially_completed') out.push({ ts: at(220), level: 'INFO', message: 'Experiment finished; aggregating results' })
  if (e.status === 'cancelled') out.push({ ts: at(120), level: 'WARN', message: 'Experiment cancelled by user' })
  return out
}
