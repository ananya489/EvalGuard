import type { Api, NewExperimentInput, NewModelInput } from './types'
import { ApiError, json, request as r, upload } from './client'
import {
  BACKEND_PROVIDERS, activityLogLine, casesToJsonFile, jobLogLine, mapActivity, mapBaseline, mapDataset, mapGate, mapGateResults, mapRegression, mapExperiment, mapModel, mapProject, mapResult, mapTestCase, mapVersion, toBackendMetrics,
  mapDatasetSummary, type DatasetSummaryDto, type ExperimentOverviewDto,
  type ActivityDto, type BaselineDto, type DatasetDto, type ExperimentDto, type GateCheckDto, type GateDto, type RegressionDto, type JobDto, type ModelDto, type Page, type ProgressDto, type ProjectDto, type ResultDto, type SummaryDto, type TestCaseDto, type VersionDto, type VersionRef,
} from './backend'
import type { Experiment, ModelConfig, Project, TestCase } from '@/types'

const PAGE = 100

/** Fetch every page of a paginated backend list. */
export async function getAll<T>(path: string): Promise<T[]> {
  const sep = path.includes('?') ? '&' : '?'
  const items: T[] = []
  for (let offset = 0; ; offset += PAGE) {
    const page = await r<Page<T>>(`${path}${sep}limit=${PAGE}&offset=${offset}`)
    items.push(...page.items)
    if (page.items.length < PAGE || items.length >= page.total) return items
  }
}

// Lookups shared by several calls

const versionsOf = (datasetId: string) => getAll<VersionDto>(`/datasets/${datasetId}/versions`)

async function versionByNumber(datasetId: string, version: number): Promise<VersionDto> {
  const found = (await versionsOf(datasetId)).find((v) => v.version_number === version)
  if (!found) throw new ApiError(404, `Dataset version ${version} not found`)
  return found
}

/** Map dataset_version_id -> (dataset id, version number) for one project. */
async function versionIndex(projectId: string): Promise<Map<string, VersionRef & { versionId: string }>> {
  const index = new Map<string, VersionRef & { versionId: string }>()
  for (const d of await getAll<DatasetDto>(`/projects/${projectId}/datasets`)) {
    for (const v of await versionsOf(d.id)) index.set(v.id, { datasetId: d.id, version: v.version_number, versionId: v.id })
  }
  return index
}

async function loadExperiment(id: string, index?: Map<string, VersionRef>): Promise<Experiment> {
  const detail = await r<ExperimentDto>(`/experiments/${id}`)
  const [progress, summary, idx] = await Promise.all([
    r<ProgressDto>(`/experiments/${id}/progress`),
    detail.status === 'draft' ? Promise.resolve(undefined) : r<SummaryDto>(`/experiments/${id}/summary`),
    index ? Promise.resolve(index) : versionIndex(detail.project_id),
  ])
  return mapExperiment(detail, { progress, summary, version: idx.get(detail.dataset_version_id) })
}

const caseFile = (cases: TestCase[], note?: string) => {
  const form = new FormData()
  form.append('file', new Blob([casesToJsonFile(cases)], { type: 'application/json' }), 'dataset.json')
  if (note) form.append('notes', note)
  return form
}

function modelPayload(i: Partial<NewModelInput>) {
  return {
    ...(i.displayName !== undefined && { name: i.displayName }),
    ...(i.temperature !== undefined && { default_temperature: i.temperature }),
    ...(i.maxOutputTokens !== undefined && { default_max_tokens: i.maxOutputTokens }),
    ...(i.timeoutSec !== undefined && { timeout_seconds: Math.min(600, Math.max(1, i.timeoutSec)) }),
  }
}

async function createExperiment(i: NewExperimentInput): Promise<Experiment> {
  const { metrics, unsupported } = toBackendMetrics(i.metrics)
  if (unsupported.length) throw new ApiError(422, `These metrics are not supported by the backend yet: ${unsupported.join(', ')}`)
  if (!metrics.length) throw new ApiError(422, 'Select at least one quality metric (exact match, F1, semantic similarity or correctness).')
  const version = await versionByNumber(i.datasetId, i.datasetVersion)
  const created = await r<ExperimentDto>(`/projects/${i.projectId}/experiments`, json('POST', {
    name: i.name, description: i.description, dataset_version_id: version.id, metrics,
    models: i.modelIds.map((id) => ({ llm_model_id: id, ...(i.settings?.timeoutSec ? { timeout_seconds: Math.min(600, i.settings.timeoutSec) } : {}) })),
    ...(metrics.includes('llm_judge') ? { judge_model_id: i.settings?.judgeModelId } : {}),
  }))
  // The wizard "runs" the experiment: submit it so workers pick it up.
  await r(`/experiments/${created.id}/submit`, json('POST'))
  return loadExperiment(created.id)
}

/** Real HTTP implementation for the FastAPI backend; preview-only features fall back to mock data. */
export const httpApi: Api = {
  projects: {
    list: async () => (await getAll<ProjectDto>('/projects')).map(mapProject),
    get: async (id) => mapProject(await r<ProjectDto>(`/projects/${id}`)),
    create: async (p) => mapProject(await r<ProjectDto>('/projects', json('POST', { name: p.name, description: p.description || undefined }))),
    update: async (id, p: Partial<Project>) => mapProject(await r<ProjectDto>(`/projects/${id}`, json('PATCH', { ...(p.name !== undefined && { name: p.name }), ...(p.description !== undefined && { description: p.description }) }))),
    remove: (id) => r(`/projects/${id}`, json('DELETE')),
    setBaseline: async (projectId, experimentId) => { await r(`/projects/${projectId}/baseline`, json('PUT', { experiment_id: experimentId })) },
  },
  datasets: {
    // One paginated request for every dataset, including its latest version.
    list: async () => (await getAll<DatasetSummaryDto>('/datasets')).map(mapDatasetSummary),
    get: async (id) => mapDataset(await r<DatasetDto>(`/datasets/${id}`), await versionsOf(id)),
    versions: async (id) => (await versionsOf(id)).map(mapVersion).sort((a, b) => b.version - a.version),
    cases: async (id, v) => {
      const version = await versionByNumber(id, v)
      return (await getAll<TestCaseDto>(`/datasets/${id}/versions/${version.id}/test-cases`)).map(mapTestCase)
    },
    create: async (i) => {
      const dataset = await r<DatasetDto>(`/projects/${i.projectId}/datasets`, json('POST', { name: i.name }))
      try {
        const version = await upload<VersionDto>(`/datasets/${dataset.id}/versions`, caseFile(i.cases, i.note))
        return mapDataset(dataset, [version])
      } catch (e) {
        // Do not leave an empty dataset behind when the upload is rejected.
        await r(`/datasets/${dataset.id}`, json('DELETE')).catch(() => undefined)
        throw e
      }
    },
    addVersion: async (id, i) => mapVersion(await upload<VersionDto>(`/datasets/${id}/versions`, caseFile(i.cases, i.note))),
  },
  models: {
    list: async () => (await getAll<ModelDto>('/models')).map(mapModel),
    create: async (i) => {
      if (!BACKEND_PROVIDERS.includes(i.provider)) throw new ApiError(422, `Provider "${i.provider}" is not supported by the backend (use gemini, groq or ollama).`)
      return mapModel(await r<ModelDto>('/models', json('POST', { ...modelPayload(i), provider: i.provider, model_identifier: i.modelId, is_active: true })))
    },
    update: async (id, p: Partial<ModelConfig>) => mapModel(await r<ModelDto>(`/models/${id}`, json('PATCH', modelPayload(p)))),
    // The registry keeps models for experiment history; "remove" deactivates.
    remove: async (id) => { await r(`/models/${id}/deactivate`, json('POST')) },
    testConnection: async (id) => {
      try {
        const res = await r<{ latency_ms: number; text: string }>(`/models/${id}/test`, json('POST', { prompt: 'Reply with the single word OK.', max_tokens: 16 }))
        return { ok: true, latencyMs: Math.round(res.latency_ms), message: `Model responded in ${Math.round(res.latency_ms)} ms` }
      } catch (e) {
        return { ok: false, latencyMs: 0, message: e instanceof Error ? e.message : 'Connection test failed' }
      }
    },
  },
  experiments: {
    // One paginated request for all experiments (models, dataset version and
    // progress included); summaries are only fetched for experiments with jobs.
    list: async () => {
      const items = await getAll<ExperimentOverviewDto>('/experiments')
      return Promise.all(items.map(async (e) => {
        const summary = e.status === 'draft' ? undefined : await r<SummaryDto>(`/experiments/${e.id}/summary`)
        return mapExperiment(e, {
          progress: { progress_percent: e.progress.progress_percent } as ProgressDto,
          summary,
          version: { datasetId: e.dataset_id, version: e.dataset_version_number },
        })
      }))
    },
    get: (id) => loadExperiment(id),
    create: createExperiment,
    update: async (id, p) => {
      if (p.name !== undefined || p.description !== undefined) {
        await r(`/experiments/${id}`, json('PATCH', { ...(p.name !== undefined && { name: p.name }), ...(p.description !== undefined && { description: p.description }) }))
      }
      return loadExperiment(id)
    },
    cancel: async (id) => { await r(`/experiments/${id}/cancel`, json('POST')); return loadExperiment(id) },
    // Retry = rerun: a new linked experiment with the same configuration, submitted straight away.
    retry: async (id) => {
      const rerun = await r<ExperimentDto>(`/experiments/${id}/rerun`, json('POST'))
      await r(`/experiments/${rerun.id}/submit`, json('POST'))
      return loadExperiment(rerun.id)
    },
    remove: (id) => r(`/experiments/${id}`, json('DELETE')),
    results: async (id) => {
      const detail = await r<ExperimentDto>(`/experiments/${id}`)
      return (await getAll<ResultDto>(`/experiments/${id}/results`)).map((x) => mapResult(x, id, detail.models ?? []))
    },
    cases: async (id) => {
      const detail = await r<ExperimentDto>(`/experiments/${id}`)
      const ref = (await versionIndex(detail.project_id)).get(detail.dataset_version_id)
      if (!ref) throw new ApiError(404, 'Dataset version not found')
      return (await getAll<TestCaseDto>(`/datasets/${ref.datasetId}/versions/${ref.versionId}/test-cases`)).map(mapTestCase)
    },
    logs: async (id) => {
      const detail = await r<ExperimentDto>(`/experiments/${id}`)
      const names = new Map((detail.models ?? []).map((m) => [m.id, m.model_name]))
      const [jobs, events] = await Promise.all([getAll<JobDto>(`/experiments/${id}/jobs`), getAll<ActivityDto>(`/experiments/${id}/activity`)])
      return [...events.map(activityLogLine), ...jobs.map((j) => jobLogLine(j, names.get(j.experiment_model_id) ?? 'model'))].sort((a, b) => a.ts.localeCompare(b.ts))
    },
  },
  regressions: {
    baselines: async () => (await r<BaselineDto[]>('/baselines')).map(mapBaseline),
    compare: async (baselineId, candidateId) => mapRegression(await r<RegressionDto>(`/regressions/compare?baseline_id=${baselineId}&candidate_id=${candidateId}`)),
  },
  qualityGates: {
    list: async () => (await r<{ items: GateDto[] }>('/quality-gates')).items.map(mapGate),
    create: async (g) => mapGate(await r<GateDto>(`/projects/${g.projectId}/quality-gates`, json('POST', { name: g.name, metric: g.metric, threshold: g.threshold, enabled: g.enabled }))),
    update: async (id, p) => mapGate(await r<GateDto>(`/quality-gates/${id}`, json('PATCH', { ...(p.name !== undefined && { name: p.name }), ...(p.threshold !== undefined && { threshold: p.threshold }), ...(p.enabled !== undefined && { enabled: p.enabled }) }))),
    remove: (id) => r(`/quality-gates/${id}`, json('DELETE')),
  },
  // Newest 200 events; the activity page filters client-side.
  activity: {
    list: async () => {
      const pages = await Promise.all([0, 100].map((offset) => r<Page<ActivityDto>>(`/activity?limit=100&offset=${offset}`)))
      return pages.flatMap((p) => p.items).map(mapActivity)
    },
  },
}

/** Server-side gate evaluation for one completed experiment (real mode). */
export const gateCheck = async (experimentId: string, projectId: string) =>
  mapGateResults(await r<GateCheckDto>(`/experiments/${experimentId}/gate-check?record=false`, json('POST')), projectId)

/** Raw backend reads used by the real-mode live monitor. */
export const liveApi = {
  detail: (id: string) => r<ExperimentDto>(`/experiments/${id}`),
  summary: (id: string) => r<SummaryDto>(`/experiments/${id}/summary`),
  recentJobs: (id: string, status: 'running' | 'failed' | 'succeeded') => r<Page<JobDto>>(`/experiments/${id}/jobs?status=${status}&limit=20`),
}
