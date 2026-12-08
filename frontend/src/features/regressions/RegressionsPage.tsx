import { AlertTriangle, CheckCircle2, Star } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ReferenceLine, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartCard, COLORS, axis, grid, tooltipStyle } from '@/components/charts/theme'
import { StatusBadge } from '@/components/common/badges'
import { PageHeader } from '@/components/common/PageHeader'
import { PreviewBanner } from '@/components/common/ModeNotice'
import { EmptyState, QueryState } from '@/components/common/states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Input, Select } from '@/components/ui/form'
import { qk, useApiMutation, useBaselines, useExperimentCases, useExperiments, useGates, useRegression } from '@/hooks/queries'
import { findRegressions, fmtPoints } from '@/lib/regression'
import { METRIC_LABELS } from '@/lib/stats'
import { api } from '@/services/api'
import { fmtDate, pct } from '@/utils/format'
import { finished } from '../overview/derive'

const SEV = { none: 'neutral', minor: 'warning', major: 'danger', critical: 'danger' } as const
export default function RegressionsPage() {
  const ex = useExperiments(), bl = useBaselines(), gates = useGates().data ?? []
  const [b, setB] = useState('exp_003'), [c, setC] = useState('exp_004'), [maxDrop, setMaxDrop] = useState<string>('')
  const exps = useMemo(() => (ex.data ?? []).filter((e) => finished(e) && e.status === 'completed'), [ex.data])
  const rep = useRegression(b, c), cases = useExperimentCases(c)
  const cand = exps.find((e) => e.id === c), base = exps.find((e) => e.id === b)
  const gateDrop = gates.find((g) => g.projectId === cand?.projectId && g.enabled && g.metric === 'correctness_drop_max')?.threshold
  const allowed = maxDrop === '' ? gateDrop ?? 5 : Number(maxDrop)
  useEffect(() => { setMaxDrop('') }, [c])
  const setBase = useApiMutation(() => api.projects.setBaseline(cand!.projectId, c), [qk.projects, qk.baselines], 'Candidate set as baseline')
  const r = rep.data
  const corr = r?.deltas.find((d) => d.metric === 'correctness')
  const failedGate = !!corr && -corr.deltaPoints > allowed
  const all = useMemo(() => findRegressions(ex.data ?? [], bl.data ?? [], allowed), [ex.data, bl.data, allowed])
  const trend = useMemo(() => (ex.data ?? []).filter((e) => finished(e) && base && e.projectId === base.projectId && e.datasetId === base.datasetId).sort((x, y) => x.createdAt.localeCompare(y.createdAt)).map((e) => ({ name: fmtDate(e.createdAt).slice(0, 6), correctness: +(e.summary!.correctness * 100).toFixed(1) })), [ex.data, base])
  const label = (id: string) => cases.data?.find((x) => x.id === id)?.input ?? ''
  return (
    <>
      <PageHeader title="Regression Testing" description="Compare a candidate against a baseline on the same dataset. Changes are shown both in percentage points (absolute) and percent (relative)." />
      <PreviewBanner feature="Baseline comparison" module="Module 12" />
      <QueryState isLoading={ex.isLoading} error={ex.error}>
        <Card className="mb-4"><CardBody className="grid gap-3 md:grid-cols-4">
          <div><label htmlFor="rb" className="mb-1 block text-xs font-medium">Baseline experiment</label><Select id="rb" value={b} onChange={(e) => setB(e.target.value)}>{exps.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</Select></div>
          <div><label htmlFor="rc" className="mb-1 block text-xs font-medium">Candidate experiment</label><Select id="rc" value={c} onChange={(e) => setC(e.target.value)}>{exps.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</Select></div>
          <div><label htmlFor="rm" className="mb-1 block text-xs font-medium">Max allowed drop (pp)</label><Input id="rm" type="number" step="0.5" value={maxDrop === '' ? String(allowed) : maxDrop} onChange={(e) => setMaxDrop(e.target.value)} /></div>
          <div className="flex items-end"><Button disabled={!cand} onClick={() => setBase.mutate(undefined)}><Star className="h-4 w-4" />Set candidate as baseline</Button></div></CardBody></Card>
        <QueryState isLoading={rep.isLoading} error={rep.error}>
          {!r ? <EmptyState title="Select experiments" description="Choose a baseline and a candidate to compare." /> : (<>
            <Card className="mb-4"><CardHeader title="Compatibility check" action={<Badge tone={r.issues.length ? 'warning' : 'success'}>{r.issues.length ? 'Warnings' : 'Compatible'}</Badge>} /><CardBody className="text-sm">
              {r.issues.length === 0 ? <p className="text-muted">Same dataset and version; metrics overlap.</p> : <ul className="list-disc space-y-1 pl-5 text-warning">{r.issues.map((i) => <li key={i}>{i}</li>)}</ul>}</CardBody></Card>
            {corr && (<div role="status" className={`mb-4 rounded-lg border p-4 ${failedGate ? 'border-danger/40 bg-danger/5' : 'border-success/40 bg-success/5'}`}>
              <div className="flex items-center gap-2 font-semibold">{failedGate ? <AlertTriangle className="h-4 w-4 text-danger" /> : <CheckCircle2 className="h-4 w-4 text-success" />}{failedGate ? 'Failed quality gate' : 'Passed quality gate'}</div>
              <dl className="mt-2 grid gap-2 text-sm sm:grid-cols-5"><div><dt className="text-xs text-muted">Baseline correctness</dt><dd className="font-medium">{pct(corr.baseline)}</dd></div><div><dt className="text-xs text-muted">Candidate correctness</dt><dd className="font-medium">{pct(corr.candidate)}</dd></div>
                <div><dt className="text-xs text-muted">Difference (absolute)</dt><dd className="font-medium">{fmtPoints(corr.deltaPoints)}</dd></div><div><dt className="text-xs text-muted">Relative change</dt><dd className="font-medium">{corr.deltaRelativePct.toFixed(1)}%</dd></div><div><dt className="text-xs text-muted">Max allowed drop</dt><dd className="font-medium">{allowed} pp</dd></div></dl></div>)}
            <div className="grid gap-4 lg:grid-cols-2">
              <ChartCard title="Baseline vs candidate" description="Score per metric (%)"><BarChart data={r.deltas.map((d) => ({ name: METRIC_LABELS[d.metric] ?? 'Pass rate', Baseline: +(d.baseline * 100).toFixed(1), Candidate: +(d.candidate * 100).toFixed(1) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis domain={[0, 100]} {...axis} /><Tooltip {...tooltipStyle} /><Legend /><Bar dataKey="Baseline" fill={COLORS[0]} radius={[2, 2, 0, 0]} /><Bar dataKey="Candidate" fill={COLORS[4]} radius={[2, 2, 0, 0]} /></BarChart></ChartCard>
              <ChartCard title="Metric difference" description="Percentage points (candidate - baseline)"><BarChart data={r.deltas.map((d) => ({ name: METRIC_LABELS[d.metric] ?? 'Pass rate', pp: +d.deltaPoints.toFixed(1) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><ReferenceLine y={-allowed} stroke={COLORS[3]} strokeDasharray="4 4" /><Bar dataKey="pp" radius={[2, 2, 0, 0]}>{r.deltas.map((d) => <Cell key={d.metric} fill={d.deltaPoints < 0 ? COLORS[3] : COLORS[1]} />)}</Bar></BarChart></ChartCard>
              <ChartCard title="Historical performance trend" description="Correctness per experiment, same project and dataset (%)"><LineChart data={trend}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis domain={[50, 100]} {...axis} /><Tooltip {...tooltipStyle} /><Line type="monotone" dataKey="correctness" stroke={COLORS[0]} strokeWidth={2} /></LineChart></ChartCard>
              <Card><CardHeader title="Regression heatmap" description="Correctness change by category (pp)" /><CardBody className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                {r.categoryDeltas.map((d) => (<div key={d.category} className="rounded-md p-3 text-center text-xs" style={{ background: d.deltaPoints < 0 ? `hsl(0 70% 50% / ${Math.min(0.6, Math.abs(d.deltaPoints) / 40)})` : `hsl(150 55% 40% / ${Math.min(0.5, d.deltaPoints / 40 + 0.1)})` }}><div className="font-medium">{d.category}</div><div className="mt-1 text-base font-semibold tabular-nums">{fmtPoints(d.deltaPoints)}</div></div>))}</CardBody></Card>
            </div>
            <div className="mt-4 grid gap-4 lg:grid-cols-3">
              <Card><CardHeader title="Metric changes" /><CardBody className="space-y-2 text-sm">{r.deltas.map((d) => (<div key={d.metric} className="flex items-center justify-between"><span>{METRIC_LABELS[d.metric] ?? 'Pass rate'}</span><span className="flex items-center gap-2"><span className="tabular-nums text-muted">{fmtPoints(d.deltaPoints)} / {d.deltaRelativePct.toFixed(1)}%</span><Badge tone={SEV[d.severity]}>{d.severity}</Badge></span></div>))}</CardBody></Card>
              <Card><CardHeader title={`Newly failed (${r.newlyFailed.length})`} /><CardBody className="max-h-64 space-y-1.5 overflow-auto text-xs">{r.newlyFailed.length === 0 ? <span className="text-muted">None</span> : r.newlyFailed.map((id) => <div key={id}><code className="font-mono text-danger">{id}</code> <span className="text-muted">{label(id).slice(0, 70)}</span></div>)}</CardBody></Card>
              <Card><CardHeader title={`Improved (${r.improved.length})`} /><CardBody className="max-h-64 space-y-1.5 overflow-auto text-xs">{r.improved.length === 0 ? <span className="text-muted">None</span> : r.improved.map((id) => <div key={id}><code className="font-mono text-success">{id}</code> <span className="text-muted">{label(id).slice(0, 70)}</span></div>)}</CardBody></Card>
            </div>
          </>)}
        </QueryState>
        <Card className="mt-4"><CardHeader title="Candidates vs project baselines" description={`Using max allowed drop of ${allowed} pp`} /><CardBody className="space-y-2">
          {all.length === 0 && <p className="text-sm text-muted">No candidates after a baseline yet.</p>}
          {all.map((x) => (<button key={x.candidate.id} type="button" onClick={() => { setB(x.baseline.id); setC(x.candidate.id) }} className="flex w-full items-center justify-between rounded-md border px-3 py-2 text-left text-sm hover:bg-elevated"><span>{x.candidate.name} <span className="text-muted">vs {x.baseline.name}</span></span><span className="flex items-center gap-2"><span className="tabular-nums">{fmtPoints(x.deltaPoints)}</span><StatusBadge status={x.exceeds ? 'failed' : 'completed'} /></span></button>))}</CardBody></Card>
      </QueryState>
    </>
  )
}
