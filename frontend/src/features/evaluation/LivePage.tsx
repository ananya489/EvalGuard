import { Activity, CheckCircle2, Clock, Loader2, RotateCcw, XCircle } from 'lucide-react'
import { useCallback, useEffect } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { SimulatedBadge, StatusBadge } from '@/components/common/badges'
import { REAL_MODE } from '@/components/common/ModeNotice'
import { KpiCard } from '@/components/common/KpiCard'
import { PageHeader } from '@/components/common/PageHeader'
import { LogViewer } from '@/components/common/viewers'
import { QueryState } from '@/components/common/states'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Progress } from '@/components/ui/misc'
import { qk, useExperiment, useModels } from '@/hooks/queries'
import { api } from '@/services/api'
import type { Experiment } from '@/types'
import { fmtDuration, fmtNum, pct } from '@/utils/format'
import { shortName } from '../overview/derive'
import { useLiveSimulation } from './useLiveSimulation'
import { useLiveBackend } from './useLiveBackend'

// Chosen once per build, so hook order never changes between renders.
const useLive = REAL_MODE ? useLiveBackend : useLiveSimulation

export default function LivePage() {
  const { experimentId = '' } = useParams()
  const nav = useNavigate(), qc = useQueryClient()
  const exp = useExperiment(experimentId), models = useModels().data ?? []
  const patch = useCallback((p: Partial<Experiment>) => { void api.experiments.update(experimentId, p).then(() => { if (p.status && p.status !== 'running') void qc.invalidateQueries({ queryKey: qk.experiments }) }) }, [experimentId, qc])
  const { state, cancel, retryFailed, resume } = useLive(exp.data, patch)
  useEffect(() => () => { void qc.invalidateQueries({ queryKey: qk.experiments }) }, [qc])
  const finished = state && ['completed', 'partially_completed', 'failed'].includes(state.status)
  const done = state ? state.completed + state.failed : 0
  return (
    <QueryState isLoading={exp.isLoading} error={exp.error} refetch={() => void exp.refetch()}>
      {exp.data && state && (<>
        <PageHeader title={exp.data.name} description={REAL_MODE ? 'Live execution monitor. Progress is read from the job queue every 2 seconds.' : 'Live execution monitor. Progress is simulated in the browser; no real model inference is happening.'} actions={<>
          {!REAL_MODE && <SimulatedBadge />}<StatusBadge status={state.status} />
          {(state.status === 'running' || (REAL_MODE && state.status === 'queued')) && <Button variant="danger" onClick={cancel}><XCircle className="h-4 w-4" />Cancel</Button>}
          {!REAL_MODE && state.status === 'cancelled' && <Button onClick={resume}>Resume</Button>}
          {!REAL_MODE && <Button disabled={state.failed === 0} onClick={retryFailed}><RotateCcw className="h-4 w-4" />Retry failed jobs</Button>}
          <Button variant={finished ? 'primary' : 'outline'} onClick={() => nav(`/experiments/${experimentId}`)}>View results</Button></>} />
        <Card className="mb-4"><CardBody className="space-y-2"><div className="flex items-center justify-between text-sm"><span className="font-medium">Overall progress</span><span className="tabular-nums">{fmtNum(done)} / {fmtNum(state.total)} ({pct(state.total ? done / state.total : 0, 0)})</span></div>
          <Progress value={state.total ? done / state.total : 0} tone={state.failed ? 'warning' : state.status === 'completed' ? 'success' : 'primary'} className="h-2.5" /></CardBody></Card>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
          <KpiCard icon={Activity} label="Total jobs" value={fmtNum(state.total)} /><KpiCard icon={Clock} label="Pending" value={fmtNum(state.pending)} tone="warning" />
          <KpiCard icon={Loader2} label="Running" value={fmtNum(state.running)} /><KpiCard icon={CheckCircle2} label="Completed" value={fmtNum(state.completed)} tone="success" />
          <KpiCard icon={XCircle} label="Failed" value={fmtNum(state.failed)} tone="danger" />{!REAL_MODE && <KpiCard icon={RotateCcw} label="Retried" value={fmtNum(state.retried)} tone="warning" />}
        </div>
        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <Card><CardHeader title="Timing" /><CardBody className="space-y-2 text-sm">
            <div className="flex justify-between"><span className="text-muted">Elapsed</span><span>{fmtDuration(state.elapsedSec)}</span></div>
            <div className="flex justify-between"><span className="text-muted">Estimated remaining</span><span>{state.etaSec === undefined ? '—' : fmtDuration(state.etaSec)}</span></div>
            <div className="flex justify-between"><span className="text-muted">Throughput</span><span>{state.throughput.toFixed(1)} jobs/s</span></div></CardBody></Card>
          <Card><CardHeader title="Per-model progress" /><CardBody className="space-y-3">
            {state.perModel.map((m) => (<div key={m.modelId}><div className="mb-1 flex justify-between text-xs"><span>{shortName(models.find((x) => x.id === m.modelId)?.displayName ?? m.modelId)}</span><span className="tabular-nums text-muted">{m.done + m.failed}/{m.total}{m.failed > 0 && <span className="text-danger"> ({m.failed} failed)</span>}</span></div><Progress value={(m.done + m.failed) / Math.max(1, m.total)} /></div>))}</CardBody></Card>
          {!REAL_MODE && <Card><CardHeader title="Worker activity" description={`${state.workers.length} workers (simulated)`} /><CardBody className="grid grid-cols-4 gap-2">
            {state.workers.map((w) => (<div key={w.id} className={`rounded-md border p-2 text-center text-xs ${w.busy ? 'border-primary/40 bg-primary/10 text-primary' : 'text-muted'}`}>W{w.id}<div>{w.busy ? 'busy' : 'idle'}</div></div>))}</CardBody></Card>}
        </div>
        <Card className="mt-4"><CardHeader title="Execution log" action={<Link className="text-xs text-primary" to={`/experiments/${experimentId}`}>Open results</Link>} /><CardBody><LogViewer lines={state.logs} follow height="h-80" /></CardBody></Card>
      </>)}
    </QueryState>
  )
}
