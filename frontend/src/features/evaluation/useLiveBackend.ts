import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback } from 'react'
import { qk } from '@/hooks/queries'
import { api } from '@/services/api'
import { jobLogLine, mapStatus } from '@/services/api/backend'
import { liveApi } from '@/services/api/httpApi'
import type { Experiment } from '@/types'
import type { LiveState } from './useLiveSimulation'

const POLL_MS = 2000
const TERMINAL = new Set(['completed', 'failed', 'cancelled'])

async function fetchLiveState(id: string): Promise<LiveState> {
  const [detail, summary, running, failed, succeeded] = await Promise.all([
    liveApi.detail(id), liveApi.summary(id), liveApi.recentJobs(id, 'running'), liveApi.recentJobs(id, 'failed'), liveApi.recentJobs(id, 'succeeded'),
  ])
  const snapshots = detail.models ?? []
  const llmId = new Map(snapshots.map((m) => [m.id, m.llm_model_id]))
  const names = new Map(snapshots.map((m) => [m.id, m.model_name]))
  const jobs = summary.overall.jobs
  const started = detail.started_at ? Date.parse(detail.started_at) : undefined
  const ended = detail.completed_at ? Date.parse(detail.completed_at) : Date.now()
  const elapsedSec = started === undefined ? 0 : Math.max(0, (ended - started) / 1000)
  const done = jobs.succeeded + jobs.failed
  const throughput = elapsedSec > 0 ? done / elapsedSec : 0
  const remaining = jobs.queued + jobs.running
  return {
    total: jobs.total, completed: jobs.succeeded, failed: jobs.failed, running: jobs.running, pending: jobs.queued, retried: 0,
    elapsedSec, throughput, etaSec: throughput > 0 && remaining > 0 ? remaining / throughput : undefined, status: mapStatus(detail.status),
    perModel: summary.models.map((m) => ({ modelId: llmId.get(m.experiment_model_id) ?? m.experiment_model_id, total: m.jobs.total, done: m.jobs.succeeded, failed: m.jobs.failed })),
    workers: [],
    logs: [...running.items, ...failed.items, ...succeeded.items]
      .map((j) => jobLogLine(j, names.get(j.experiment_model_id) ?? 'model'))
      .sort((a, b) => a.ts.localeCompare(b.ts)),
  }
}

/** Real-mode live monitor: polls the backend until the experiment finishes. Same shape as useLiveSimulation. */
export function useLiveBackend(exp: Experiment | undefined) {
  const qc = useQueryClient()
  const id = exp?.id ?? ''
  const live = useQuery({
    queryKey: [...qk.experiments, id, 'live'],
    queryFn: () => fetchLiveState(id),
    enabled: !!id,
    refetchInterval: (q) => (q.state.data && TERMINAL.has(q.state.data.status) ? false : POLL_MS),
  })
  const cancel = useCallback(() => {
    void api.experiments.cancel(id).then(() => qc.invalidateQueries({ queryKey: qk.experiments }))
  }, [id, qc])
  const noop = useCallback(() => undefined, [])
  return { state: live.data, cancel, retryFailed: noop, resume: noop }
}
