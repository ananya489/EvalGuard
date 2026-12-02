import type { ColumnDef } from '@tanstack/react-table'
import { Download, Upload } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartCard, COLORS, axis, grid, tooltipStyle } from '@/components/charts/theme'
import { StatusBadge } from '@/components/common/badges'
import { KpiCard } from '@/components/common/KpiCard'
import { PageHeader } from '@/components/common/PageHeader'
import { QueryState } from '@/components/common/states'
import { DataTable } from '@/components/tables/DataTable'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Modal } from '@/components/ui/dialog'
import { Select } from '@/components/ui/form'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useDataset, useDatasetCases, useDatasetVersions } from '@/hooks/queries'
import { downloadCsv, downloadJson } from '@/utils/download'
import { fmtDate, fmtNum } from '@/utils/format'
import type { DatasetVersion, TestCase } from '@/types'

function Compare({ id, versions }: { id: string; versions: DatasetVersion[] }) {
  const [a, setA] = useState(versions[1]?.version ?? versions[0]?.version ?? 1), [b, setB] = useState(versions[0]?.version ?? 1)
  const ca = useDatasetCases(id, a).data, cb = useDatasetCases(id, b).data
  const diff = useMemo(() => {
    if (!ca || !cb) return undefined
    const ma = new Map(ca.map((c) => [c.id, c])), mb = new Map(cb.map((c) => [c.id, c]))
    return { added: cb.filter((c) => !ma.has(c.id)), removed: ca.filter((c) => !mb.has(c.id)), changed: cb.filter((c) => { const o = ma.get(c.id); return o && (o.input !== c.input || o.expected_output !== c.expected_output) }) }
  }, [ca, cb])
  const sel = (v: number, set: (n: number) => void, label: string) => <Select aria-label={label} className="w-32" value={v} onChange={(e) => set(Number(e.target.value))}>{versions.map((x) => <option key={x.version} value={x.version}>v{x.version}</option>)}</Select>
  return (<div className="space-y-4"><div className="flex items-center gap-2 text-sm">Compare {sel(a, setA, 'Base version')} to {sel(b, setB, 'Target version')}</div>
    {diff && (<div className="grid gap-3 sm:grid-cols-3">{[['Added', diff.added], ['Removed', diff.removed], ['Changed', diff.changed]].map(([l, items]) => (<Card key={l as string}><CardHeader title={`${l} (${(items as TestCase[]).length})`} /><CardBody className="max-h-60 space-y-1 overflow-auto text-xs">{(items as TestCase[]).length === 0 ? <span className="text-muted">None</span> : (items as TestCase[]).slice(0, 30).map((c) => <div key={c.id}><code className="font-mono text-muted">{c.id}</code> {c.input.slice(0, 60)}</div>)}</CardBody></Card>))}</div>)}</div>)
}
export default function DatasetDetailPage() {
  const { datasetId = '' } = useParams()
  const nav = useNavigate()
  const ds = useDataset(datasetId), vs = useDatasetVersions(datasetId)
  const [ver, setVer] = useState<number>(), [open, setOpen] = useState<TestCase>()
  const current = ver ?? ds.data?.currentVersion ?? 0
  const cs = useDatasetCases(datasetId, current)
  const cases = useMemo(() => cs.data ?? [], [cs.data])
  const cats = useMemo(() => Object.entries(cases.reduce<Record<string, number>>((m, c) => ({ ...m, [c.category ?? 'Uncategorised']: (m[c.category ?? 'Uncategorised'] ?? 0) + 1 }), {})).map(([name, count]) => ({ name, count })), [cases])
  const cols: ColumnDef<TestCase>[] = [
    { id: 'id', header: 'ID', accessorFn: (c) => c.id, cell: ({ row }) => <code className="font-mono text-xs">{row.original.id}</code> },
    { id: 'input', header: 'Input', accessorFn: (c) => c.input, cell: ({ row }) => <span className="line-clamp-2 max-w-md">{row.original.input}</span> },
    { id: 'exp', header: 'Expected output', accessorFn: (c) => c.expected_output, cell: ({ row }) => <span className="line-clamp-2 max-w-md text-muted">{row.original.expected_output}</span> },
    { id: 'ctx', header: 'Context', accessorFn: (c) => c.context ?? '', cell: ({ row }) => row.original.context ? <span className="text-xs">Yes</span> : <span className="text-muted">-</span> },
    { id: 'cat', header: 'Category', accessorFn: (c) => c.category ?? '' },
  ]
  const exportRows = cases.map((c) => ({ ...c }))
  return (
    <QueryState isLoading={ds.isLoading || vs.isLoading} error={ds.error ?? vs.error} refetch={() => void ds.refetch()}>
      {ds.data && (<>
        <PageHeader title={ds.data.name} description={`Dataset ${ds.data.id}`} actions={<>
          <Button onClick={() => downloadCsv(`${ds.data!.id}-v${current}.csv`, exportRows)}><Download className="h-4 w-4" />CSV</Button>
          <Button onClick={() => downloadJson(`${ds.data!.id}-v${current}.json`, exportRows)}><Download className="h-4 w-4" />JSON</Button>
          <Button variant="primary" onClick={() => nav(`/datasets/new?dataset=${datasetId}`)}><Upload className="h-4 w-4" />Upload new version</Button></>} />
        <div className="mb-4 grid gap-3 sm:grid-cols-4"><KpiCard icon={Upload} label="Current version" value={`v${ds.data.currentVersion}`} /><KpiCard icon={Download} label="Test cases (viewing)" value={fmtNum(cases.length)} hint={`v${current}`} /><KpiCard icon={Upload} label="Format" value={ds.data.format.toUpperCase()} /><Card className="p-4"><div className="text-xs text-muted">Validation</div><div className="mt-3"><StatusBadge status={ds.data.validation} /></div></Card></div>
        <Tabs defaultValue="cases">
          <TabsList><TabsTrigger value="cases">Test cases</TabsTrigger><TabsTrigger value="categories">Categories</TabsTrigger><TabsTrigger value="versions">Version history</TabsTrigger><TabsTrigger value="compare">Compare versions</TabsTrigger></TabsList>
          <TabsContent value="cases"><div className="mb-3 flex items-center gap-2 text-sm">Version <Select aria-label="Dataset version" className="w-28" value={current} onChange={(e) => setVer(Number(e.target.value))}>{(vs.data ?? []).map((v) => <option key={v.id} value={v.version}>v{v.version}</option>)}</Select></div>
            <QueryState isLoading={cs.isLoading} error={cs.error}><DataTable data={cases} columns={cols} searchPlaceholder="Search test cases..." onRowClick={setOpen} /></QueryState></TabsContent>
          <TabsContent value="categories"><ChartCard title="Category distribution" description={`Test cases per category (v${current})`}><BarChart data={cats}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis allowDecimals={false} {...axis} /><Tooltip {...tooltipStyle} /><Bar dataKey="count" fill={COLORS[0]} radius={[3, 3, 0, 0]} /></BarChart></ChartCard></TabsContent>
          <TabsContent value="versions"><Card><CardBody className="space-y-2">{(vs.data ?? []).map((v) => (<div key={v.id} className="flex items-center justify-between rounded-md border px-3 py-2 text-sm"><div><b>v{v.version}</b> <span className="text-muted">- {v.note ?? 'No note'}</span></div><div className="text-xs text-muted">{fmtNum(v.testCaseCount)} cases · {fmtDate(v.createdAt)}</div></div>))}</CardBody></Card></TabsContent>
          <TabsContent value="compare">{(vs.data?.length ?? 0) < 2 ? <p className="text-sm text-muted">At least two versions are needed to compare.</p> : <Compare id={datasetId} versions={vs.data ?? []} />}</TabsContent>
        </Tabs>
        <Modal side open={!!open} onOpenChange={(o) => !o && setOpen(undefined)} title={`Test case ${open?.id ?? ''}`}>
          {open && <div className="space-y-4 text-sm"><div><div className="mb-1 text-xs font-medium text-muted">Input</div><p className="whitespace-pre-wrap">{open.input}</p></div><div><div className="mb-1 text-xs font-medium text-muted">Expected output</div><p className="whitespace-pre-wrap">{open.expected_output}</p></div>{open.context && <div><div className="mb-1 text-xs font-medium text-muted">Context</div><p className="whitespace-pre-wrap rounded-md bg-elevated p-2">{open.context}</p></div>}<div className="text-xs text-muted">Category: {open.category ?? '-'}</div></div>}
        </Modal>
      </>)}
    </QueryState>
  )
}
