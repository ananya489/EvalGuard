import type { ColumnDef } from '@tanstack/react-table'
import { BarChart3, MoreHorizontal, Plus, Radio, RotateCcw, Trash2, XCircle } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { StatusBadge } from '@/components/common/badges'
import { REAL_MODE } from '@/components/common/ModeNotice'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryState } from '@/components/common/states'
import { DataTable } from '@/components/tables/DataTable'
import { Button } from '@/components/ui/button'
import { Select } from '@/components/ui/form'
import { Menu, MenuItem } from '@/components/ui/menu'
import { Progress } from '@/components/ui/misc'
import { qk, useApiMutation, useExperiments, useModels, useProjects } from '@/hooks/queries'
import { api } from '@/services/api'
import { useUi } from '@/stores/ui'
import type { Experiment } from '@/types'
import { fmtDate, fmtDuration, fmtNum, pct, titleCase } from '@/utils/format'
import { shortName } from '../overview/derive'

const STATUSES = ['created', 'queued', 'running', 'completed', 'partially_completed', 'failed', 'cancelled']
export default function ExperimentsPage() {
  const nav = useNavigate()
  const scoped = useUi((s) => s.projectId)
  const ex = useExperiments(), projects = useProjects().data ?? [], models = useModels().data ?? []
  const [status, setStatus] = useState('all'), [del, setDel] = useState<Experiment>()
  const inv = [qk.experiments, qk.projects]
  const cancel = useApiMutation(api.experiments.cancel, inv, 'Experiment cancelled')
  const retry = useApiMutation(api.experiments.retry, inv, 'Retry queued')
  const remove = useApiMutation(api.experiments.remove, inv, 'Experiment deleted')
  const rows = useMemo(() => (ex.data ?? []).filter((e) => (scoped === 'all' || e.projectId === scoped) && (status === 'all' || e.status === status)), [ex.data, scoped, status])
  const live = (e: Experiment) => e.status === 'running' || e.status === 'queued'
  const cols: ColumnDef<Experiment>[] = [
    { id: 'name', header: 'Experiment', accessorFn: (e) => e.name, cell: ({ row }) => <span className="font-medium">{row.original.name}</span> },
    { id: 'project', header: 'Project', accessorFn: (e) => projects.find((p) => p.id === e.projectId)?.name ?? '' },
    { id: 'ds', header: 'Dataset version', accessorFn: (e) => `${e.datasetId} v${e.datasetVersion}`, cell: ({ row }) => <code className="font-mono text-xs">{row.original.datasetId.replace('ds_', '')}@v{row.original.datasetVersion}</code> },
    { id: 'models', header: 'Models', enableSorting: false, accessorFn: (e) => e.modelIds.map((m) => models.find((x) => x.id === m)?.displayName ?? m).join(' '), cell: ({ row }) => <span className="text-xs">{row.original.modelIds.map((m) => shortName(models.find((x) => x.id === m)?.displayName ?? m)).join(', ')}</span> },
    { id: 'cases', header: 'Cases', accessorFn: (e) => e.testCaseCount, cell: ({ row }) => fmtNum(row.original.testCaseCount) },
    { id: 'progress', header: 'Progress', accessorFn: (e) => e.progress, cell: ({ row }) => <div className="flex w-28 items-center gap-2"><Progress value={row.original.progress} tone={row.original.status === 'failed' ? 'danger' : row.original.status === 'completed' ? 'success' : 'primary'} /><span className="text-xs tabular-nums text-muted">{pct(row.original.progress, 0)}</span></div> },
    { id: 'status', header: 'Status', accessorFn: (e) => e.status, cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    { id: 'score', header: 'Avg score', accessorFn: (e) => e.avgScore ?? -1, cell: ({ row }) => pct(row.original.avgScore) },
    { id: 'dur', header: 'Duration', accessorFn: (e) => e.durationSec ?? -1, cell: ({ row }) => fmtDuration(row.original.durationSec) },
    { id: 'created', header: 'Created', accessorFn: (e) => e.createdAt, cell: ({ row }) => fmtDate(row.original.createdAt) },
    { id: 'act', header: '', enableSorting: false, cell: ({ row }) => { const e = row.original; return (
      <div onClick={(ev) => ev.stopPropagation()}><Menu label={`Actions for ${e.name}`} trigger={<span className="p-1.5"><MoreHorizontal className="h-4 w-4" /></span>}>
        {(close) => (<><MenuItem onClick={() => { close(); nav(`/experiments/${e.id}`) }}><BarChart3 className="h-3.5 w-3.5" />View results</MenuItem>
          {live(e) && <MenuItem onClick={() => { close(); nav(`/experiments/${e.id}/live`) }}><Radio className="h-3.5 w-3.5" />Live monitor</MenuItem>}
          {live(e) && <MenuItem onClick={() => { close(); cancel.mutate(e.id) }}><XCircle className="h-3.5 w-3.5" />Cancel</MenuItem>}
          {(e.status === 'failed' || e.status === 'partially_completed' || e.status === 'cancelled') && <MenuItem onClick={() => { close(); retry.mutate(e.id); nav(`/experiments/${e.id}/live`) }}><RotateCcw className="h-3.5 w-3.5" />Retry</MenuItem>}
          <MenuItem className="text-danger" onClick={() => { close(); setDel(e) }}><Trash2 className="h-3.5 w-3.5" />Delete</MenuItem></>)}
      </Menu></div>) } },
  ]
  return (
    <>
      <PageHeader title="Experiments" description={REAL_MODE ? 'Batch evaluation runs across models and datasets, executed by background workers.' : 'Batch evaluation runs across models and datasets (simulated execution).'} actions={<Button variant="primary" onClick={() => nav('/experiments/new')}><Plus className="h-4 w-4" />New experiment</Button>} />
      <QueryState isLoading={ex.isLoading} error={ex.error} refetch={() => void ex.refetch()}>
        <DataTable data={rows} columns={cols} searchPlaceholder="Search experiments..." initialSort={[{ id: 'created', desc: true }]} onRowClick={(e) => nav(live(e) ? `/experiments/${e.id}/live` : `/experiments/${e.id}`)}
          toolbar={<Select aria-label="Filter by status" className="w-44" value={status} onChange={(e) => setStatus(e.target.value)}><option value="all">All statuses</option>{STATUSES.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select>} />
      </QueryState>
      <ConfirmDialog open={!!del} onOpenChange={(o) => !o && setDel(undefined)} title="Delete experiment" description={`Delete "${del?.name}" and its results? This cannot be undone.`} onConfirm={() => del && remove.mutate(del.id)} />
    </>
  )
}
