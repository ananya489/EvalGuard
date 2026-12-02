import { beforeEach, describe, expect, it } from 'vitest'
import { mockApi } from '@/services/mock/mockApi'
import { resetDb } from '@/services/mock/db'
import { PROFILES } from '@/mocks/seed'

beforeEach(() => { localStorage.clear(); resetDb() })

describe('mock API', () => {
  it('seeds interconnected data meeting the spec minimums', async () => {
    const [p, d, m, e] = await Promise.all([mockApi.projects.list(), mockApi.datasets.list(), mockApi.models.list(), mockApi.experiments.list()])
    expect(p.length).toBeGreaterThanOrEqual(3); expect(d.length).toBeGreaterThanOrEqual(5); expect(m.length).toBeGreaterThanOrEqual(5); expect(e.length).toBeGreaterThanOrEqual(10)
    const statuses = new Set(e.map((x) => x.status))
    expect(statuses.has('completed') && statuses.has('running') && statuses.has('failed')).toBe(true)
    for (const x of e) { expect(p.some((q) => q.id === x.projectId)).toBe(true); expect(x.modelIds.every((id) => m.some((q) => q.id === id))).toBe(true) }
  })
  it('results are deterministic across calls', async () => {
    const a = await mockApi.experiments.results('exp_002'), b = await mockApi.experiments.results('exp_002')
    expect(a.map((r) => r.scores[0]?.value)).toEqual(b.map((r) => r.scores[0]?.value))
    expect(a.length).toBe(24 * 4)
  })
  it('model quality profile drives scores', async () => {
    const e = await mockApi.experiments.get('exp_003')
    expect(Math.abs(e.summary!.passRate - PROFILES.mdl_gemini.quality)).toBeLessThan(0.06)
  })
  it('spec regression example fails the 5pp gate', async () => {
    const r = await mockApi.regressions.compare('exp_003', 'exp_004')
    const c = r.deltas.find((x) => x.metric === 'correctness')!
    expect(c.deltaPoints).toBeLessThan(-5); expect(r.gatePassed).toBe(false); expect(r.newlyFailed.length).toBeGreaterThan(0); expect(r.compatible).toBe(true)
  })
  it('flags incompatible datasets', async () => {
    const r = await mockApi.regressions.compare('exp_003', 'exp_008')
    expect(r.compatible).toBe(false); expect(r.issues.length).toBeGreaterThan(0)
  })
  it('persists created projects and deletes cascade', async () => {
    const p = await mockApi.projects.create({ name: 'Test', description: '', status: 'active' })
    expect((await mockApi.projects.list()).some((x) => x.id === p.id)).toBe(true)
    await mockApi.projects.remove('prj_support')
    expect((await mockApi.datasets.list()).every((d) => d.projectId !== 'prj_support')).toBe(true)
  })
  it('never stores credential values on models', async () => {
    const m = await mockApi.models.list()
    expect(m.every((x) => x.credentialRef === 'none' || x.credentialRef.startsWith('secret://'))).toBe(true)
  })
  it('creates experiments as queued simulated runs', async () => {
    const e = await mockApi.experiments.create({ name: 'T', projectId: 'prj_cs_tutor', datasetId: 'ds_cs_fundamentals', datasetVersion: 2, modelIds: ['mdl_gemini', 'mdl_llama_groq'], caseIds: ['cs_fundamentals-001', 'cs_fundamentals-002'], metrics: ['correctness'], thresholds: {}, settings: { concurrency: 2, maxRetries: 1, timeoutSec: 10 } })
    expect(e.status).toBe('queued'); expect(e.simulated).toBe(true); expect(e.testCaseCount * e.modelIds.length).toBe(4)
  })
})
