import type { ColumnDef } from '@tanstack/react-table'
import { Upload } from 'lucide-react'
import { useMemo } from 'react'
import { useQueries } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { StatusBadge } from '@/components/common/badges'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryState } from '@/components/common/states'
import { DataTable } from '@/components/tables/DataTable'
import { Button } from '@/components/ui/button'
import { qk, useDatasets, useProjects } from '@/hooks/queries'
import { api } from '@/services/api'
import { useUi } from '@/stores/ui'
import type { Dataset } from '@/types'
import { fmtDate, fmtNum } from '@/utils/format'

export default function DatasetsPage() {
  const nav = useNavigate()
  const projectId = useUi((s) => s.projectId)
  const ds = useDatasets(), projects = useProjects().data ?? []
  const list = useMemo(() => (ds.data ?? []).filter((d) => projectId === 'all' || d.projectId === projectId), [ds.data, projectId])
  const vq = useQueries({ queries: list.map((d) => ({ queryKey: [...qk.datasets, d.id, 'versions'], queryFn: () => api.datasets.versions(d.id) })) })
  const count = (d: Dataset, i: number) => vq[i]?.data?.find((v) => v.version === d.currentVersion)?.testCaseCount
  const idx = new Map(list.map((d, i) => [d.id, i]))
  const cols: ColumnDef<Dataset>[] = [
    { id: 'name', header: 'Dataset', accessorFn: (d) => d.name, cell: ({ row }) => <span className="font-medium">{row.original.name}</span> },
    { id: 'id', header: 'ID', accessorFn: (d) => d.id, cell: ({ row }) => <code className="font-mono text-xs text-muted">{row.original.id}</code> },
    { id: 'project', header: 'Project', accessorFn: (d) => projects.find((p) => p.id === d.projectId)?.name ?? d.projectId },
    { id: 'fmt', header: 'Format', accessorFn: (d) => d.format.toUpperCase() },
    { id: 'cases', header: 'Test cases', accessorFn: (d) => count(d, idx.get(d.id)!) ?? 0, cell: ({ row }) => fmtNum(count(row.original, idx.get(row.original.id)!)) },
    { id: 'ver', header: 'Version', accessorFn: (d) => d.currentVersion, cell: ({ row }) => `v${row.original.currentVersion}` },
    { id: 'val', header: 'Validation', accessorFn: (d) => d.validation, cell: ({ row }) => <StatusBadge status={row.original.validation} /> },
    { id: 'created', header: 'Created', accessorFn: (d) => d.createdAt, cell: ({ row }) => fmtDate(row.original.createdAt) },
    { id: 'upd', header: 'Updated', accessorFn: (d) => d.updatedAt, cell: ({ row }) => fmtDate(row.original.updatedAt) },
  ]
  return (
    <>
      <PageHeader title="Datasets" description="Versioned evaluation datasets with client-side validation." actions={<Button variant="primary" onClick={() => nav('/datasets/new')}><Upload className="h-4 w-4" />Upload dataset</Button>} />
      <QueryState isLoading={ds.isLoading} error={ds.error} refetch={() => void ds.refetch()}><DataTable data={list} columns={cols} searchPlaceholder="Search datasets..." onRowClick={(d) => nav(`/datasets/${d.id}`)} /></QueryState>
    </>
  )
}
