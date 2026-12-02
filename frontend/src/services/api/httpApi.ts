import type { Api } from './types'
import { json, request as r } from './client'

/** Real HTTP implementation targeting the provisional FastAPI contract. Not exercised until a backend exists. */
export const httpApi: Api = {
  projects: {
    list: () => r('/projects'), get: (id) => r(`/projects/${id}`), create: (p) => r('/projects', json('POST', p)),
    update: (id, p) => r(`/projects/${id}`, json('PATCH', p)), remove: (id) => r(`/projects/${id}`, json('DELETE')),
    setBaseline: (projectId, experimentId) => r(`/projects/${projectId}/baseline`, json('PUT', { experimentId })),
  },
  datasets: {
    list: () => r('/datasets'), get: (id) => r(`/datasets/${id}`), versions: (id) => r(`/datasets/${id}/versions`),
    cases: (id, v) => r(`/datasets/${id}/versions/${v}/cases`), create: (i) => r('/datasets/upload', json('POST', i)),
    addVersion: (id, i) => r(`/datasets/${id}/versions`, json('POST', i)),
  },
  models: {
    list: () => r('/models'), create: (i) => r('/models', json('POST', i)), update: (id, p) => r(`/models/${id}`, json('PATCH', p)),
    remove: (id) => r(`/models/${id}`, json('DELETE')), testConnection: (id) => r(`/models/${id}/test`, json('POST')),
  },
  experiments: {
    list: () => r('/experiments'), get: (id) => r(`/experiments/${id}`), create: (i) => r('/experiments', json('POST', i)),
    update: (id, p) => r(`/experiments/${id}`, json('PATCH', p)), cancel: (id) => r(`/experiments/${id}/cancel`, json('POST')),
    retry: (id) => r(`/experiments/${id}/retry`, json('POST')), remove: (id) => r(`/experiments/${id}`, json('DELETE')),
    results: (id) => r(`/experiments/${id}/results`), cases: (id) => r(`/experiments/${id}/cases`), logs: (id) => r(`/experiments/${id}/logs`),
  },
  regressions: { baselines: () => r('/regressions/baselines'), compare: (b, c) => r(`/regressions?baseline=${b}&candidate=${c}`) },
  qualityGates: {
    list: () => r('/quality-gates'), create: (g) => r('/quality-gates', json('POST', g)),
    update: (id, p) => r(`/quality-gates/${id}`, json('PATCH', p)), remove: (id) => r(`/quality-gates/${id}`, json('DELETE')),
  },
  activity: { list: () => r('/activity') },
}
