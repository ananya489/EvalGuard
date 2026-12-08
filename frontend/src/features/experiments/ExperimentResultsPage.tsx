import type { ColumnDef } from '@tanstack/react-table'
import { Download, Radio, Star } from 'lucide-react'
import { useMemo } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartCard, COLORS, axis, grid, tooltipStyle } from '@/components/charts/theme'
import { StatusBadge } from '@/components/common/badges'
import { ModeBadge } from '@/components/common/ModeNotice'
import { KpiCard } from '@/components/common/KpiCard'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryState } from '@/components/common/states'
import { JsonViewer, LogViewer } from '@/components/common/viewers'
import { DataTable } from '@/components/tables/DataTable'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { qk, useApiMutation, useExperiment, useExperimentCases, useLogs, useModels, useResults } from '@/hooks/queries'
import { METRIC_LABELS } from '@/lib/stats'
import { api } from '@/services/api'
import type { ModelStats } from '@/types'
import { downloadCsv, downloadJson } from '@/utils/download'
import { fmtDuration, fmtMoney, fmtMs, fmtNum, pct } from '@/utils/format'
import { shortName } from '../overview/derive'
import { ResultsTable } from './ResultsTable'

export default function ExperimentResultsPage() {
  const { experimentId = '' } = useParams()
  const nav = useNavigate()
  const exp = useExperiment(experimentId), res = useResults(experimentId), cases = useExperimentCases(experimentId), logs = useLogs(experimentId), models = useModels().data ?? []
  const base = useApiMutation(() => api.projects.setBaseline(exp.data!.projectId, experimentId), [qk.projects, qk.baselines], 'Set as project baseline')
  const e = exp.data, s = e?.summary
  const mname = (id: string) => shortName(models.find((m) => m.id === id)?.displayName ?? id)
  const metricAvg = useMemo(() => {
    const out: Record<string, Record<string, number[]>> = {}
    for (const r of res.data ?? []) for (const sc of r.scores) { ((out[sc.metric] ??= {})[r.modelId] ??= []).push(sc.value) }
    return out
  }, [res.data])
  const metricRows = Object.entries(metricAvg).map(([metric, byM]) => ({ metric: METRIC_LABELS[metric] ?? metric, ...Object.fromEntries(Object.entries(byM).map(([m, v]) => [mname(m), +((v.reduce((a, b) => a + b, 0) / v.length) * 100).toFixed(1)])) }))
  const mcols: ColumnDef<ModelStats>[] = [
    { id: 'm', header: 'Model', accessorFn: (m) => mname(m.modelId), cell: ({ row }) => <span className="font-medium">{mname(row.original.modelId)}</span> },
    { id: 'n', header: 'Responses', accessorFn: (m) => m.n }, { id: 'c', header: 'Correctness', accessorFn: (m) => m.correctness, cell: ({ row }) => pct(row.original.correctness) },
    { id: 'p', header: 'Pass rate', accessorFn: (m) => m.passRate, cell: ({ row }) => pct(row.original.passRate) }, { id: 'l', header: 'Avg latency', accessorFn: (m) => m.avgLatencyMs, cell: ({ row }) => fmtMs(row.original.avgLatencyMs) },
    { id: 't', header: 'Tokens', accessorFn: (m) => m.tokens, cell: ({ row }) => fmtNum(row.original.tokens) }, { id: 'k', header: 'Cost', accessorFn: (m) => m.costUsd, cell: ({ row }) => fmtMoney(row.original.costUsd) }, { id: 'e', header: 'Error rate', accessorFn: (m) => m.errorRate, cell: ({ row }) => pct(row.original.errorRate) },
  ]
  const exportRows = (res.data ?? []).map((r) => ({ job: r.jobId, model: r.modelId, case: r.testCaseId, passed: r.passed, latency_ms: r.latencyMs, tokens: r.tokens, error: r.error ?? '', ...Object.fromEntries(r.scores.map((x) => [x.metric, x.value.toFixed(3)])) }))
  const live = e && (e.status === 'running' || e.status === 'queued')
  return (
    <QueryState isLoading={exp.isLoading || res.isLoading} error={exp.error ?? res.error} refetch={() => void exp.refetch()}>
      {e && (<>
        <PageHeader title={e.name} description={e.description} actions={<><ModeBadge simulated={e.simulated} /><StatusBadge status={e.status} />
          {live && <Button variant="primary" onClick={() => nav(`/experiments/${e.id}/live`)}><Radio className="h-4 w-4" />Live monitor</Button>}
          <Button onClick={() => base.mutate(undefined)} disabled={e.status !== 'completed'}><Star className="h-4 w-4" />Set as baseline</Button>
          <Button onClick={() => downloadCsv(`${e.id}-results.csv`, exportRows)}><Download className="h-4 w-4" />CSV</Button><Button onClick={() => downloadJson(`${e.id}-results.json`, res.data)}><Download className="h-4 w-4" />JSON</Button></>} />
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <KpiCard icon={Download} label="Responses evaluated" value={fmtNum(s?.responses)} hint={`${e.modelIds.length} model(s) · dataset v${e.datasetVersion}`} /><KpiCard icon={Download} label="Avg correctness" value={pct(s?.correctness)} tone="success" />
          <KpiCard icon={Download} label="Pass rate" value={pct(s?.passRate)} tone="success" hint={`Duration ${fmtDuration(e.durationSec)}`} /><KpiCard icon={Download} label="Tokens / est. cost" value={`${fmtNum(s?.tokens)} / ${fmtMoney(s?.costUsd)}`} tone="warning" />
        </div>
        <Tabs defaultValue="overview" className="mt-5">
          <TabsList><TabsTrigger value="overview">Overview</TabsTrigger><TabsTrigger value="models">Model Results</TabsTrigger><TabsTrigger value="cases">Test Cases</TabsTrigger><TabsTrigger value="failed">Failed Cases</TabsTrigger><TabsTrigger value="metrics">Metrics</TabsTrigger><TabsTrigger value="logs">Execution Logs</TabsTrigger><TabsTrigger value="config">Configuration</TabsTrigger></TabsList>
          <TabsContent value="overview"><div className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Correctness and pass rate by model" description="%"><BarChart data={(s?.byModel ?? []).map((m) => ({ name: mname(m.modelId), correctness: +(m.correctness * 100).toFixed(1), passRate: +(m.passRate * 100).toFixed(1) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis domain={[0, 100]} {...axis} /><Tooltip {...tooltipStyle} /><Legend /><Bar dataKey="correctness" fill={COLORS[0]} radius={[3, 3, 0, 0]} /><Bar dataKey="passRate" fill={COLORS[1]} radius={[3, 3, 0, 0]} /></BarChart></ChartCard>
            <ChartCard title="Average latency by model" description="ms"><BarChart data={(s?.byModel ?? []).map((m) => ({ name: mname(m.modelId), latency: Math.round(m.avgLatencyMs) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><Bar dataKey="latency" fill={COLORS[4]} radius={[3, 3, 0, 0]} /></BarChart></ChartCard></div></TabsContent>
          <TabsContent value="models"><DataTable noSearch data={s?.byModel ?? []} columns={mcols} /></TabsContent>
          <TabsContent value="cases"><ResultsTable results={res.data ?? []} cases={cases.data ?? []} models={models} /></TabsContent>
          <TabsContent value="failed"><ResultsTable failedOnly results={(res.data ?? []).filter((r) => !r.passed)} cases={cases.data ?? []} models={models} /></TabsContent>
          <TabsContent value="metrics"><ChartCard title="Average score per metric" description="% by model" height={300}><BarChart data={metricRows}><CartesianGrid {...grid} /><XAxis dataKey="metric" {...axis} /><YAxis domain={[0, 100]} {...axis} /><Tooltip {...tooltipStyle} /><Legend />{(s?.byModel ?? []).map((m, i) => <Bar key={m.modelId} dataKey={mname(m.modelId)} fill={COLORS[i % COLORS.length]} radius={[3, 3, 0, 0]} />)}</BarChart></ChartCard></TabsContent>
          <TabsContent value="logs"><Card><CardHeader title="Execution logs" description="Generated by the mock simulator" /><CardBody><LogViewer lines={logs.data ?? []} height="h-96" /></CardBody></Card></TabsContent>
          <TabsContent value="config"><Card><CardHeader title="Experiment configuration" /><CardBody><JsonViewer data={{ id: e.id, dataset: `${e.datasetId}@v${e.datasetVersion}`, models: e.modelIds, test_cases: e.testCaseCount, metrics: e.metrics, thresholds: e.thresholds, settings: e.settings }} /><p className="mt-3 text-xs text-muted">Project: <Link className="text-primary" to={`/projects/${e.projectId}`}>{e.projectId}</Link></p></CardBody></Card></TabsContent>
        </Tabs>
      </>)}
    </QueryState>
  )
}
