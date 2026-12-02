import type { ColumnDef } from '@tanstack/react-table'
import { LayoutGrid, List, MoreHorizontal, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { StatusBadge } from '@/components/common/badges'
import { PageHeader } from '@/components/common/PageHeader'
import { EmptyState, QueryState } from '@/components/common/states'
import { DataTable } from '@/components/tables/DataTable'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Input, Select } from '@/components/ui/form'
import { Menu, MenuItem } from '@/components/ui/menu'
import { qk, useApiMutation, useDatasets, useExperiments, useProjects } from '@/hooks/queries'
import { api } from '@/services/api'
import type { Project } from '@/types'
import { fmtDate, pct } from '@/utils/format'
import { ProjectFormDialog } from './ProjectFormDialog'

export default function ProjectsPage() {
  const nav = useNavigate()
  const [sp, setSp] = useSearchParams()
  const { data = [], isLoading, error, refetch } = useProjects()
  const ds = useDatasets().data ?? [], ex = useExperiments().data ?? []
  const [view, setView] = useState<'grid' | 'table'>('grid'), [q, setQ] = useState(''), [status, setStatus] = useState('all')
  const [edit, setEdit] = useState<Project | undefined>(), [create, setCreate] = useState(false), [del, setDel] = useState<Project>()
  useEffect(() => { if (sp.get('new')) { setCreate(true); setSp({}, { replace: true }) } }, [sp, setSp])
  const createM = useApiMutation(api.projects.create, [qk.projects], 'Project created')
  const updateM = useApiMutation((a: { id: string; patch: Partial<Project> }) => api.projects.update(a.id, a.patch), [qk.projects], 'Project updated')
  const delM = useApiMutation(api.projects.remove, [qk.projects, qk.datasets, qk.experiments], 'Project deleted')
  const counts = (id: string) => ({ d: ds.filter((x) => x.projectId === id).length, e: ex.filter((x) => x.projectId === id).length })
  const rows = useMemo(() => data.filter((p) => (status === 'all' || p.status === status) && (p.name + p.description).toLowerCase().includes(q.toLowerCase())), [data, q, status])
  const actions = (p: Project) => (
    <Menu label={`Actions for ${p.name}`} trigger={<span className="p-1.5"><MoreHorizontal className="h-4 w-4" /></span>}>
      {(close) => (<><MenuItem onClick={() => { close(); setEdit(p) }}><Pencil className="h-3.5 w-3.5" />Edit</MenuItem><MenuItem className="text-danger" onClick={() => { close(); setDel(p) }}><Trash2 className="h-3.5 w-3.5" />Delete</MenuItem></>)}
    </Menu>
  )
  const cols: ColumnDef<Project>[] = [
    { id: 'name', header: 'Project', accessorFn: (p) => p.name, cell: ({ row }) => <div><div className="font-medium">{row.original.name}</div><div className="max-w-md truncate text-xs text-muted">{row.original.description}</div></div> },
    { id: 'datasets', header: 'Datasets', accessorFn: (p) => counts(p.id).d },
    { id: 'experiments', header: 'Experiments', accessorFn: (p) => counts(p.id).e },
    { id: 'last', header: 'Last evaluation', accessorFn: (p) => p.lastEvaluationAt ?? '', cell: ({ row }) => fmtDate(row.original.lastEvaluationAt) },
    { id: 'baseline', header: 'Baseline', accessorFn: (p) => p.baselineScore ?? -1, cell: ({ row }) => pct(row.original.baselineScore) },
    { id: 'status', header: 'Status', accessorFn: (p) => p.status, cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    { id: 'actions', header: '', enableSorting: false, cell: ({ row }) => <div onClick={(e) => e.stopPropagation()}>{actions(row.original)}</div> },
  ]
  return (
    <>
      <PageHeader title="Projects" description="Group datasets, experiments and baselines per AI application." actions={<Button variant="primary" onClick={() => setCreate(true)}><Plus className="h-4 w-4" />New project</Button>} />
      <QueryState isLoading={isLoading} error={error} refetch={() => void refetch()}>
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <div className="relative w-full max-w-xs"><Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted" aria-hidden /><Input aria-label="Search projects" className="pl-8" placeholder="Search projects..." value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <Select aria-label="Filter by status" className="w-36" value={status} onChange={(e) => setStatus(e.target.value)}><option value="all">All statuses</option><option value="active">Active</option><option value="archived">Archived</option></Select>
          <div className="ml-auto flex rounded-md border">
            <Button variant={view === 'grid' ? 'primary' : 'ghost'} size="icon" aria-label="Grid view" aria-pressed={view === 'grid'} onClick={() => setView('grid')}><LayoutGrid className="h-4 w-4" /></Button>
            <Button variant={view === 'table' ? 'primary' : 'ghost'} size="icon" aria-label="Table view" aria-pressed={view === 'table'} onClick={() => setView('table')}><List className="h-4 w-4" /></Button>
          </div>
        </div>
        {rows.length === 0 ? <EmptyState title="No projects found" description="Create a project or adjust your filters." action={<Button variant="primary" onClick={() => setCreate(true)}>New project</Button>} /> : view === 'table' ? (
          <DataTable noSearch data={rows} columns={cols} onRowClick={(p) => nav(`/projects/${p.id}`)} />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {rows.map((p) => { const c = counts(p.id); return (
              <Card key={p.id} className="flex flex-col p-4 transition-colors hover:border-primary/50">
                <div className="flex items-start justify-between gap-2"><button type="button" className="text-left font-medium hover:text-primary" onClick={() => nav(`/projects/${p.id}`)}>{p.name}</button>{actions(p)}</div>
                <p className="mt-1 line-clamp-2 flex-1 text-xs text-muted">{p.description}</p>
                <dl className="mt-3 grid grid-cols-3 gap-2 text-xs"><div><dt className="text-muted">Datasets</dt><dd className="font-medium">{c.d}</dd></div><div><dt className="text-muted">Experiments</dt><dd className="font-medium">{c.e}</dd></div><div><dt className="text-muted">Baseline</dt><dd className="font-medium">{pct(p.baselineScore)}</dd></div></dl>
                <div className="mt-3 flex items-center justify-between text-xs text-muted"><span>Last eval {fmtDate(p.lastEvaluationAt)}</span><StatusBadge status={p.status} /></div>
              </Card>) })}
          </div>
        )}
      </QueryState>
      <ProjectFormDialog open={create} onOpenChange={setCreate} onSubmit={(v) => createM.mutate(v)} />
      <ProjectFormDialog open={!!edit} onOpenChange={(o) => !o && setEdit(undefined)} project={edit} onSubmit={(v) => edit && updateM.mutate({ id: edit.id, patch: v })} />
      <ConfirmDialog open={!!del} onOpenChange={(o) => !o && setDel(undefined)} title="Delete project" description={`Delete "${del?.name}" and all of its datasets, experiments and quality gates? This cannot be undone.`} onConfirm={() => del && delM.mutate(del.id)} />
    </>
  )
}
