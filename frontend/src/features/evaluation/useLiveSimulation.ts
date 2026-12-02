import { useCallback, useEffect, useRef, useState } from 'react'
import { rng } from '@/mocks/rng'
import type { Experiment, ExperimentStatus, LogLine } from '@/types'

export interface LiveState { total: number; completed: number; failed: number; running: number; pending: number; retried: number; elapsedSec: number; throughput: number; etaSec?: number; status: ExperimentStatus; perModel: { modelId: string; total: number; done: number; failed: number }[]; workers: { id: number; busy: boolean }[]; logs: LogLine[] }
interface Sim { total: number; completed: number; failed: number; retried: number; tick: number; startedAt: number; perDone: number[]; perFail: number[]; recent: number[]; logs: LogLine[]; status: ExperimentStatus }
const TICK_MS = 800
const line = (level: LogLine['level'], message: string): LogLine => ({ ts: new Date().toISOString(), level, message })

/** Simulated, deterministic-ish execution. Timers are cleared on unmount / experiment change. Not real inference. */
export function useLiveSimulation(exp: Experiment | undefined, onPatch: (p: Partial<Experiment>) => void) {
  const sim = useRef<Sim | null>(null)
  const timer = useRef<ReturnType<typeof setInterval> | null>(null)
  const patch = useRef(onPatch); patch.current = onPatch
  const [, force] = useState(0)
  const stop = useCallback(() => { if (timer.current) { clearInterval(timer.current); timer.current = null } }, [])
  const conc = exp?.settings?.concurrency ?? 4
  const models = exp?.modelIds ?? []

  const start = useCallback(() => {
    const s = sim.current; if (!s || !exp || timer.current) return
    s.status = 'running'; s.startedAt = Date.now() - s.tick * TICK_MS; s.logs.push(line('INFO', 'Worker pool started')); patch.current({ status: 'running' })
    timer.current = setInterval(() => {
      const r = rng(`${exp.id}:${s.tick++}`)
      const pending = s.total - s.completed - s.failed
      const n = Math.min(pending, Math.max(1, Math.round(conc * (0.7 + r() * 1.3))))
      let ok = 0
      for (let i = 0; i < n; i++) {
        const m = (s.completed + s.failed) % Math.max(1, models.length)
        const w = (i % conc) + 1
        s.logs.push(line('INFO', `Worker-${w} claimed evaluation job`))
        if (r() < 0.12) { s.retried++; s.logs.push(line('WARN', 'Provider rate limit encountered'), line('INFO', 'Retry scheduled')) }
        if (r() < 0.03) { s.failed++; s.perFail[m]++; s.logs.push(line('ERROR', `Job failed after ${exp.settings?.maxRetries ?? 2} retries`)); continue }
        s.completed++; s.perDone[m]++; ok++
        s.logs.push(line('INFO', 'Model response received (simulated)'), line('INFO', 'Evaluation score calculated'))
      }
      s.recent.push(ok); if (s.recent.length > 6) s.recent.shift()
      if (s.logs.length > 400) s.logs.splice(0, s.logs.length - 400)
      const progress = (s.completed + s.failed) / s.total
      if (s.completed + s.failed >= s.total) {
        stop(); s.status = s.failed > 0 ? 'partially_completed' : 'completed'
        s.logs.push(line(s.failed ? 'WARN' : 'INFO', s.failed ? `Experiment finished with ${s.failed} failed job(s)` : 'Experiment finished; aggregating results'))
        patch.current({ status: s.status, progress: 1 })
      } else if (s.tick % 3 === 0) patch.current({ progress })
      force((x) => x + 1)
    }, TICK_MS)
    force((x) => x + 1)
  }, [exp, conc, models.length, stop])

  const id = exp?.id
  useEffect(() => {
    if (!exp) return
    const total = Math.max(1, exp.testCaseCount * exp.modelIds.length), done = Math.round(exp.progress * total)
    const per = exp.modelIds.map((_, i) => Math.floor(done / exp.modelIds.length) + (i < done % exp.modelIds.length ? 1 : 0))
    sim.current = { total, completed: done, failed: exp.status === 'failed' || exp.status === 'partially_completed' ? Math.max(1, Math.round(total * 0.05)) : 0, retried: 0, tick: 0, startedAt: Date.now(), perDone: per, perFail: exp.modelIds.map(() => 0), recent: [], status: exp.status,
      logs: [line('INFO', `Experiment initialized: ${exp.name} (simulated)`), line('INFO', `Dataset version loaded: ${exp.datasetId} v${exp.datasetVersion}`), line('INFO', `${total} inference tasks queued`)] }
    if (exp.status === 'failed' || exp.status === 'partially_completed') { sim.current.completed = Math.min(sim.current.completed, total - sim.current.failed); sim.current.logs.push(line('ERROR', 'Previous run ended with failed jobs')) }
    if (exp.status === 'running' || exp.status === 'queued') start()
    force((x) => x + 1)
    return stop
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  const cancel = useCallback(() => { const s = sim.current; if (!s) return; stop(); s.status = 'cancelled'; s.logs.push(line('WARN', 'Experiment cancelled by user')); patch.current({ status: 'cancelled', progress: (s.completed + s.failed) / s.total }); force((x) => x + 1) }, [stop])
  const retryFailed = useCallback(() => {
    const s = sim.current; if (!s || s.failed === 0) return
    s.logs.push(line('INFO', `Retrying ${s.failed} failed job(s)`)); s.retried += s.failed; s.failed = 0; s.perFail = s.perFail.map(() => 0); stop(); start()
  }, [stop, start])
  const resume = useCallback(() => { const s = sim.current; if (s && (s.status === 'cancelled' || s.status === 'queued')) start() }, [start])

  const s = sim.current
  let state: LiveState | undefined
  if (s) {
    const pending = s.total - s.completed - s.failed, running = s.status === 'running' ? Math.min(conc, pending) : 0
    const rate = s.recent.length ? s.recent.reduce((a, b) => a + b, 0) / (s.recent.length * (TICK_MS / 1000)) : 0
    state = { total: s.total, completed: s.completed, failed: s.failed, running, pending: pending - running, retried: s.retried, elapsedSec: s.status === 'running' ? (Date.now() - s.startedAt) / 1000 : s.tick * TICK_MS / 1000, throughput: rate, etaSec: s.status === 'running' && rate > 0 ? pending / rate : undefined, status: s.status,
      perModel: models.map((modelId, i) => ({ modelId, total: Math.round(s.total / models.length), done: s.perDone[i] ?? 0, failed: s.perFail[i] ?? 0 })), workers: Array.from({ length: conc }, (_, i) => ({ id: i + 1, busy: i < running })), logs: s.logs }
  }
  return { state, cancel, retryFailed, resume }
}
