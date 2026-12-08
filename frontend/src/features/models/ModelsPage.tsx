import type { ColumnDef } from '@tanstack/react-table'
import { Copy, MoreHorizontal, Pencil, Plus, PlugZap, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { ExecutionBadge, ProviderBadge, StatusBadge } from '@/components/common/badges'
import { REAL_MODE } from '@/components/common/ModeNotice'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryState } from '@/components/common/states'
import { DataTable } from '@/components/tables/DataTable'
import { Button } from '@/components/ui/button'
import { Menu, MenuItem } from '@/components/ui/menu'
import { qk, useApiMutation, useModels } from '@/hooks/queries'
import type { ModelForm } from '@/schemas/model'
import { api } from '@/services/api'
import { toast } from '@/stores/toast'
import type { ModelConfig } from '@/types'
import { fmtDate, fmtMs } from '@/utils/format'
import { ModelFormDialog } from './ModelFormDialog'

export default function ModelsPage() {
  const [sp, setSp] = useSearchParams()
  const { data = [], isLoading, error, refetch } = useModels()
  const [dlg, setDlg] = useState<{ open: boolean; model?: Partial<ModelConfig> }>({ open: false })
  const [del, setDel] = useState<ModelConfig>(), [testing, setTesting] = useState<string>()
  useEffect(() => { if (sp.get('new')) { setDlg({ open: true }); setSp({}, { replace: true }) } }, [sp, setSp])
  const create = useApiMutation(api.models.create, [qk.models], 'Model configuration created')
  const update = useApiMutation((a: { id: string; v: ModelForm }) => api.models.update(a.id, a.v), [qk.models], 'Model configuration updated')
  const remove = useApiMutation(api.models.remove, [qk.models], 'Model configuration deleted')
  const test = useApiMutation(async (id: string) => { setTesting(id); try { const r = await api.models.testConnection(id); (r.ok ? toast.success : toast.error)(r.message + ` (${r.latencyMs}ms)`); return r } finally { setTesting(undefined) } }, [qk.models])
  const dup = (m: ModelConfig) => setDlg({ open: true, model: { ...m, id: undefined, displayName: `${m.displayName} (copy)` } })
  const cols: ColumnDef<ModelConfig>[] = [
    { id: 'name', header: 'Display name', accessorFn: (m) => m.displayName, cell: ({ row }) => <span className="font-medium">{row.original.displayName}</span> },
    { id: 'provider', header: 'Provider', accessorFn: (m) => m.provider, cell: ({ row }) => <ProviderBadge provider={row.original.provider} /> },
    { id: 'modelId', header: 'Model ID', accessorFn: (m) => m.modelId, cell: ({ row }) => <code className="font-mono text-xs">{row.original.modelId}</code> },
    { id: 'exec', header: 'Execution', accessorFn: (m) => m.execution, cell: ({ row }) => <ExecutionBadge execution={row.original.execution} /> },
    { id: 'status', header: 'Status', accessorFn: (m) => m.status, cell: ({ row }) => testing === row.original.id ? <span className="text-xs text-muted">Testing...</span> : <StatusBadge status={row.original.status} /> },
    { id: 'lat', header: 'Avg latency', accessorFn: (m) => m.avgLatencyMs ?? 0, cell: ({ row }) => fmtMs(row.original.avgLatencyMs) },
    { id: 'last', header: 'Last evaluated', accessorFn: (m) => m.lastEvaluatedAt ?? '', cell: ({ row }) => fmtDate(row.original.lastEvaluatedAt) },
    { id: 'act', header: '', enableSorting: false, cell: ({ row }) => { const m = row.original; return (
      <Menu label={`Actions for ${m.displayName}`} trigger={<span className="p-1.5"><MoreHorizontal className="h-4 w-4" /></span>}>
        {(close) => (<><MenuItem onClick={() => { close(); test.mutate(m.id) }}><PlugZap className="h-3.5 w-3.5" />Test connection</MenuItem><MenuItem onClick={() => { close(); setDlg({ open: true, model: m }) }}><Pencil className="h-3.5 w-3.5" />Edit</MenuItem><MenuItem onClick={() => { close(); dup(m) }}><Copy className="h-3.5 w-3.5" />Duplicate</MenuItem><MenuItem className="text-danger" onClick={() => { close(); setDel(m) }}><Trash2 className="h-3.5 w-3.5" />Delete</MenuItem></>)}
      </Menu>) } },
  ]
  return (
    <>
      <PageHeader title="Model Registry" description={REAL_MODE ? 'Register Gemini, Groq and Ollama models. Connection tests send one short prompt to the provider. Removing a model deactivates it so past experiments stay intact.' : 'Register cloud and local models. Multiple configurations of the same model are allowed. Connection tests are simulated.'} actions={<Button variant="primary" onClick={() => setDlg({ open: true })}><Plus className="h-4 w-4" />Add model</Button>} />
      <QueryState isLoading={isLoading} error={error} refetch={() => void refetch()}><DataTable data={data} columns={cols} searchPlaceholder="Search models..." /></QueryState>
      <ModelFormDialog open={dlg.open} onOpenChange={(o) => setDlg((d) => ({ ...d, open: o }))} model={dlg.model}
        onSubmit={(v) => (dlg.model?.id ? update.mutate({ id: dlg.model.id, v }) : create.mutate(v))} />
      <ConfirmDialog open={!!del} onOpenChange={(o) => !o && setDel(undefined)} title="Delete model configuration" description={`Delete "${del?.displayName}"? Existing experiment results are not affected.`} onConfirm={() => del && remove.mutate(del.id)} />
    </>
  )
}
