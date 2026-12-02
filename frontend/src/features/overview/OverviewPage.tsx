import type { ColumnDef } from '@tanstack/react-table'
import { Activity, CheckCircle2, Database, FlaskConical, FolderKanban, Gauge, Layers, TrendingDown, UploadCloud, Plus, Play } from 'lucide-react'
import { useMemo } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartCard, COLORS, axis, grid, tooltipStyle } from '@/components/charts/theme'
import { StatusBadge } from '@/components/common/badges'
import { KpiCard } from '@/components/common/KpiCard'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryState } from '@/components/common/states'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Progress } from '@/components/ui/misc'
import { DataTable } from '@/components/tables/DataTable'
import { useBaselines, useDatasets, useExperiments, useModels, useProjects } from '@/hooks/queries'
import { findRegressions } from '@/lib/regression'
import { fmtDate, fmtMs, fmtNum, pct } from '@/utils/format'
import type { Experiment } from '@/types'
import { finished, modelAgg, shortName } from './derive'

const cols: ColumnDef<Experiment>[] = [
  { id: 'name', header: 'Experiment', accessorFn: (e) => e.name, cell: ({ row }) => <Link className="font-medium hover:text-primary" to={`/experiments/${row.original.id}`}>{row.original.name}</Link> },
  { id: 'status', header: 'Status', accessorFn: (e) => e.status, cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  { id: 'score', header: 'Avg score', accessorFn: (e) => e.avgScore ?? -1, cell: ({ row }) => pct(row.original.avgScore) },
  { id: 'created', header: 'Created', accessorFn: (e) => e.createdAt, cell: ({ row }) => fmtDate(row.original.createdAt) },
]
export default function OverviewPage() {
  const nav = useNavigate()
  const p = useProjects(), d = useDatasets(), e = useExperiments(), m = useModels(), b = useBaselines()
  const loading = p.isLoading || d.isLoading || e.isLoading || m.isLoading || b.isLoading
  const error = p.error ?? d.error ?? e.error ?? m.error ?? b.error
  const exps = useMemo(() => e.data ?? [], [e.data]), models = useMemo(() => m.data ?? [], [m.data])
  const done = useMemo(() => exps.filter(finished).sort((x, y) => x.createdAt.localeCompare(y.createdAt)), [exps])
  const agg = useMemo(() => modelAgg(exps, models), [exps, models])
  const regs = useMemo(() => findRegressions(exps, b.data ?? []).filter((r) => r.exceeds), [exps, b.data])
  const responses = done.reduce((a, x) => a + x.summary!.responses, 0)
  const passes = done.reduce((a, x) => a + x.summary!.passRate * x.summary!.responses, 0)
  const corr = done.reduce((a, x) => a + x.summary!.correctness * x.summary!.responses, 0) / (responses || 1)
  const active = exps.filter((x) => x.status === 'running' || x.status === 'queued')
  const series = done.map((x) => ({ name: fmtDate(x.createdAt).slice(0, 6), correctness: +(x.summary!.correctness * 100).toFixed(1), passRate: +(x.summary!.passRate * 100).toFixed(1), tokens: x.summary!.tokens, cost: +x.summary!.costUsd.toFixed(4) }))
  const failed = responses - passes
  return (
    <>
      <PageHeader title="Overview" description="Evaluation health across all projects. All results shown are produced by the mock simulator." />
      <QueryState isLoading={loading} error={error} refetch={() => void e.refetch()}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <KpiCard icon={FolderKanban} label="Projects" value={String(p.data?.length ?? 0)} hint={`${p.data?.filter((x) => x.status === 'active').length} active`} />
          <KpiCard icon={Database} label="Datasets" value={String(d.data?.length ?? 0)} hint="across all projects" />
          <KpiCard icon={FlaskConical} label="Experiments" value={String(exps.length)} hint={`${done.length} with results`} />
          <KpiCard icon={Layers} label="Responses evaluated" value={fmtNum(responses)} hint="simulated" />
          <KpiCard icon={Gauge} label="Avg correctness" value={pct(corr)} hint="response-weighted" tone="success" />
          <KpiCard icon={CheckCircle2} label="Pass rate" value={pct(passes / (responses || 1))} hint={`${fmtNum(Math.round(failed))} failed responses`} tone="success" />
          <KpiCard icon={Activity} label="Active jobs" value={String(active.length)} hint={`${exps.filter((x) => x.status === 'running').length} running, ${exps.filter((x) => x.status === 'queued').length} queued`} tone="warning" />
          <KpiCard icon={TrendingDown} label="Regressions" value={String(regs.length)} hint="beyond 5 pp vs baseline" tone={regs.length ? 'danger' : 'success'} />
        </div>
        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          <ChartCard title="Evaluation performance over time" description="Correctness and pass rate per completed experiment (%)">
            <LineChart data={series}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis domain={[50, 100]} {...axis} /><Tooltip {...tooltipStyle} /><Legend />
              <Line type="monotone" dataKey="correctness" stroke={COLORS[0]} dot={false} strokeWidth={2} /><Line type="monotone" dataKey="passRate" name="pass rate" stroke={COLORS[1]} dot={false} strokeWidth={2} /></LineChart>
          </ChartCard>
          <ChartCard title="Model quality comparison" description="Mean correctness across all experiments (%)">
            <BarChart data={agg.map((x) => ({ name: x.name, correctness: +(x.correctness * 100).toFixed(1) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis domain={[0, 100]} {...axis} /><Tooltip {...tooltipStyle} /><Bar dataKey="correctness" fill={COLORS[0]} radius={[3, 3, 0, 0]} /></BarChart>
          </ChartCard>
          <ChartCard title="Average model latency" description="Milliseconds per response">
            <BarChart data={agg.map((x) => ({ name: x.name, latency: Math.round(x.latencyMs) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><Bar dataKey="latency" fill={COLORS[4]} radius={[3, 3, 0, 0]} /></BarChart>
          </ChartCard>
          <ChartCard title="Pass / fail distribution" description="All evaluated responses">
            <PieChart><Pie data={[{ name: 'Passed', value: Math.round(passes) }, { name: 'Failed', value: Math.round(failed) }]} dataKey="value" innerRadius={55} outerRadius={85} paddingAngle={2} stroke="none"><Cell fill={COLORS[1]} /><Cell fill={COLORS[3]} /></Pie><Tooltip {...tooltipStyle} /><Legend /></PieChart>
          </ChartCard>
          <ChartCard title="Token consumption" description="Total tokens per experiment">
            <AreaChart data={series}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><Area type="monotone" dataKey="tokens" stroke={COLORS[5]} fill={COLORS[5]} fillOpacity={0.2} /></AreaChart>
          </ChartCard>
          <ChartCard title="Estimated API cost" description="USD per experiment (mock pricing)">
            <LineChart data={series}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><Line type="monotone" dataKey="cost" stroke={COLORS[2]} strokeWidth={2} dot={false} /></LineChart>
          </ChartCard>
        </div>
        <div className="mt-4 grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2"><CardHeader title="Recent experiments" action={<Button size="sm" variant="ghost" onClick={() => nav('/experiments')}>View all</Button>} />
            <CardBody><DataTable noSearch pageSize={5} data={exps} columns={cols} /></CardBody></Card>
          <Card><CardHeader title="Quick actions" /><CardBody className="grid gap-2">
            <Button onClick={() => nav('/projects?new=1')}><Plus className="h-4 w-4" />Create project</Button>
            <Button onClick={() => nav('/datasets/new')}><UploadCloud className="h-4 w-4" />Upload dataset</Button>
            <Button variant="primary" onClick={() => nav('/experiments/new')}><Play className="h-4 w-4" />Run evaluation</Button></CardBody></Card>
          <Card><CardHeader title="Active evaluation runs" /><CardBody className="space-y-4">
            {active.length === 0 && <p className="text-sm text-muted">No active runs.</p>}
            {active.map((x) => (<div key={x.id}><div className="mb-1 flex justify-between text-sm"><Link className="font-medium hover:text-primary" to={`/experiments/${x.id}/live`}>{x.name}</Link><span className="text-muted">{pct(x.progress, 0)}</span></div><Progress value={x.progress} /></div>))}</CardBody></Card>
          <Card><CardHeader title="Recent regressions" /><CardBody className="space-y-3">
            {regs.length === 0 && <p className="text-sm text-muted">No regressions beyond threshold.</p>}
            {regs.map((r) => (<Link key={r.candidate.id} to="/regressions" className="block rounded-md border border-danger/30 bg-danger/5 p-2.5 text-sm"><div className="font-medium">{r.candidate.name}</div><div className="text-xs text-muted">vs {r.baseline.name}: <span className="font-medium text-danger">{r.deltaPoints.toFixed(1)} pp</span> correctness</div></Link>))}</CardBody></Card>
          <Card><CardHeader title="Model availability" /><CardBody className="space-y-2">
            {models.map((x) => (<div key={x.id} className="flex items-center justify-between text-sm"><span className="flex items-center gap-2"><span className={`h-2 w-2 rounded-full ${x.status === 'connected' ? 'bg-success' : x.status === 'failed' ? 'bg-danger' : 'bg-warning'}`} />{shortName(x.displayName)}</span><span className="text-xs text-muted">{x.status} · {fmtMs(x.avgLatencyMs)}</span></div>))}</CardBody></Card>
        </div>
      </QueryState>
    </>
  )
}
