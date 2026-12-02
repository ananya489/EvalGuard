import { useMutation, useQuery, useQueryClient, type QueryKey } from '@tanstack/react-query'
import { api } from '@/services/api'
import type { NewExperimentInput } from '@/services/api/types'
import { toast } from '@/stores/toast'

export const qk = {
  projects: ['projects'] as const, datasets: ['datasets'] as const, models: ['models'] as const, experiments: ['experiments'] as const,
  gates: ['gates'] as const, activity: ['activity'] as const, baselines: ['baselines'] as const,
}
export const useProjects = () => useQuery({ queryKey: qk.projects, queryFn: api.projects.list })
export const useProject = (id: string) => useQuery({ queryKey: [...qk.projects, id], queryFn: () => api.projects.get(id) })
export const useDatasets = () => useQuery({ queryKey: qk.datasets, queryFn: api.datasets.list })
export const useDataset = (id: string) => useQuery({ queryKey: [...qk.datasets, id], queryFn: () => api.datasets.get(id) })
export const useDatasetVersions = (id: string) => useQuery({ queryKey: [...qk.datasets, id, 'versions'], queryFn: () => api.datasets.versions(id) })
export const useDatasetCases = (id: string, v: number) => useQuery({ queryKey: [...qk.datasets, id, 'cases', v], queryFn: () => api.datasets.cases(id, v), enabled: !!id && v > 0 })
export const useModels = () => useQuery({ queryKey: qk.models, queryFn: api.models.list })
export const useExperiments = () => useQuery({ queryKey: qk.experiments, queryFn: api.experiments.list })
export const useExperiment = (id: string) => useQuery({ queryKey: [...qk.experiments, id], queryFn: () => api.experiments.get(id) })
export const useResults = (id?: string) => useQuery({ queryKey: [...qk.experiments, id, 'results'], queryFn: () => api.experiments.results(id!), enabled: !!id })
export const useExperimentCases = (id?: string) => useQuery({ queryKey: [...qk.experiments, id, 'cases'], queryFn: () => api.experiments.cases(id!), enabled: !!id })
export const useLogs = (id: string) => useQuery({ queryKey: [...qk.experiments, id, 'logs'], queryFn: () => api.experiments.logs(id) })
export const useGates = () => useQuery({ queryKey: qk.gates, queryFn: api.qualityGates.list })
export const useActivity = () => useQuery({ queryKey: qk.activity, queryFn: api.activity.list })
export const useBaselines = () => useQuery({ queryKey: qk.baselines, queryFn: api.regressions.baselines })
export const useRegression = (b?: string, c?: string) => useQuery({ queryKey: ['regression', b, c], queryFn: () => api.regressions.compare(b!, c!), enabled: !!b && !!c })

/** Mutation helper: invalidates the given keys (plus activity) and surfaces toasts. */
export function useApiMutation<A, R>(fn: (a: A) => Promise<R>, invalidate: QueryKey[], success?: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => { invalidate.concat([qk.activity as unknown as QueryKey]).forEach((k) => void qc.invalidateQueries({ queryKey: k })); if (success) toast.success(success) },
    onError: (e: Error) => toast.error(e.message),
  })
}
export const useCreateExperiment = () => useApiMutation((i: NewExperimentInput) => api.experiments.create(i), [qk.experiments, qk.projects], 'Experiment created')
