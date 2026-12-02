import type { ColumnDef } from '@tanstack/react-table'
import { useNavigate, useParams } from 'react-router-dom'
import { useState } from 'react'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { StatusBadge } from '@/components/common/badges'
import { KpiCard } from '@/components/common/KpiCard'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryState } from '@/components/common/states'
import { DataTable } from '@/components/tables/DataTable'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Select } from '@/components/ui/form'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { qk, useApiMutation, useBaselines, useDatasets, useExperiments, useProject } from '@/hooks/queries'
import { api } from '@/services/api'
import type { Dataset, Experiment } from '@/types'
import { fmtDate, pct } from '@/utils/format'
import { ProjectFormDialog } from './ProjectFormDialog'
import type { ProjectForm } from '@/schemas/project'
import { Database, FlaskConical, Gauge } from 'lucide-react'

export default function ProjectDetailPage() {
  const { projectId = '' } = useParams()
  const nav = useNavigate()
  const proj = useProject(projectId), ds = useDatasets(), ex = useExperiments(), bl = useBaselines()
  const [edit, setEdit] = useState(false), [del, setDel] = useState(false), [pick, setPick] = useState('')
  const upd = useApiMutation((v: ProjectForm) => api.projects.update(projectId, v), [qk.projects], 'Project updated')
  const rm = useApiMutation(() => api.projects.remove(projectId), [qk.projects, qk.datasets, qk.experiments], 'Project deleted')
  const base = useApiMutation((id: string) => api.projects.setBaseline(projectId, id), [qk.projects, qk.baselines], 'Baseline updated')
  const p = proj.data
  const datasets = (ds.data ?? []).filter((d) => d.projectId === projectId), exps = (ex.data ?? []).filter((e) => e.projectId === projectId)
  const eligible = exps.filter((e) => e.status === 'completed')
  const current = bl.data?.find((b) => b.projectId === projectId)
  const dCols: ColumnDef<Dataset>[] = [{ id: 'n', header: 'Dataset', accessorFn: (d) => d.name }, { id: 'v', header: 'Version', accessorFn: (d) => d.currentVersion, cell: ({ row }) => `v${row.original.currentVersion}` }, { id: 'f', header: 'Format', accessorFn: (d) => d.format.toUpperCase() }, { id: 'u', header: 'Updated', accessorFn: (d) => d.updatedAt, cell: ({ row }) => fmtDate(row.original.updatedAt) }]
  const eCols: ColumnDef<Experiment>[] = [{ id: 'n', header: 'Experiment', accessorFn: (e) => e.name }, { id: 's', header: 'Status', accessorFn: (e) => e.status, cell: ({ row }) => <StatusBadge status={row.original.status} /> }, { id: 'a', header: 'Avg score', accessorFn: (e) => e.avgScore ?? -1, cell: ({ row }) => pct(row.original.avgScore) }, { id: 'c', header: 'Created', accessorFn: (e) => e.createdAt, cell: ({ row }) => fmtDate(row.original.createdAt) }]
  return (
    <QueryState isLoading={proj.isLoading} error={proj.error} refetch={() => void proj.refetch()}>
      {p && (<>
        <PageHeader title={p.name} description={p.description} actions={<><StatusBadge status={p.status} /><Button onClick={() => nav('/experiments/new')}>New experiment</Button></>} />
        <Tabs defaultValue="overview">
          <TabsList><TabsTrigger value="overview">Overview</TabsTrigger><TabsTrigger value="datasets">Datasets</TabsTrigger><TabsTrigger value="experiments">Experiments</TabsTrigger><TabsTrigger value="baselines">Baselines</TabsTrigger><TabsTrigger value="settings">Settings</TabsTrigger></TabsList>
          <TabsContent value="overview"><div className="grid gap-3 sm:grid-cols-3"><KpiCard icon={Database} label="Datasets" value={String(datasets.length)} /><KpiCard icon={FlaskConical} label="Experiments" value={String(exps.length)} /><KpiCard icon={Gauge} label="Baseline score" value={pct(p.baselineScore)} hint={`Last evaluation ${fmtDate(p.lastEvaluationAt)}`} tone="success" /></div>
            <div className="mt-4"><DataTable noSearch pageSize={5} data={exps} columns={eCols} onRowClick={(e) => nav(`/experiments/${e.id}`)} /></div></TabsContent>
          <TabsContent value="datasets"><DataTable data={datasets} columns={dCols} onRowClick={(d) => nav(`/datasets/${d.id}`)} emptyTitle="No datasets in this project" /></TabsContent>
          <TabsContent value="experiments"><DataTable data={exps} columns={eCols} onRowClick={(e) => nav(`/experiments/${e.id}`)} emptyTitle="No experiments yet" /></TabsContent>
          <TabsContent value="baselines"><Card><CardHeader title="Baseline experiment" description="Regression tests compare candidates against this experiment." /><CardBody className="space-y-3">
            <p className="text-sm">Current: <b>{exps.find((e) => e.id === current?.experimentId)?.name ?? 'None set'}</b>{current && <span className="text-muted"> (set {fmtDate(current.setAt)})</span>}</p>
            <div className="flex max-w-lg gap-2"><Select aria-label="Select baseline experiment" value={pick} onChange={(e) => setPick(e.target.value)}><option value="">Choose a completed experiment...</option>{eligible.map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</Select><Button variant="primary" disabled={!pick} onClick={() => base.mutate(pick)}>Set baseline</Button></div></CardBody></Card></TabsContent>
          <TabsContent value="settings"><Card><CardHeader title="Project settings" /><CardBody className="flex gap-2"><Button onClick={() => setEdit(true)}>Edit details</Button><Button variant="danger" onClick={() => setDel(true)}>Delete project</Button></CardBody></Card></TabsContent>
        </Tabs>
        <ProjectFormDialog open={edit} onOpenChange={setEdit} project={p} onSubmit={(v) => upd.mutate(v)} />
        <ConfirmDialog open={del} onOpenChange={setDel} title="Delete project" description={`Delete "${p.name}" and everything in it? This cannot be undone.`} onConfirm={() => rm.mutate(undefined, { onSuccess: () => nav('/projects') })} />
      </>)}
    </QueryState>
  )
}
