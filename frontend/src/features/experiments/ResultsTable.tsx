import type { ColumnDef } from '@tanstack/react-table'
import { useMemo, useState } from 'react'
import { DataTable } from '@/components/tables/DataTable'
import { Badge } from '@/components/ui/badge'
import { Input, Select } from '@/components/ui/form'
import type { EvaluationResult, ModelConfig, TestCase } from '@/types'
import { fmtMs, fmtNum, pct } from '@/utils/format'
import { shortName } from '../overview/derive'
import { ResponseDrawer } from './ResponseDrawer'

interface Row extends EvaluationResult { tc: TestCase; correctness?: number }
export function ResultsTable({ results, cases, models, failedOnly = false }: { results: EvaluationResult[]; cases: TestCase[]; models: ModelConfig[]; failedOnly?: boolean }) {
  const [model, setModel] = useState('all'), [category, setCategory] = useState('all'), [status, setStatus] = useState(failedOnly ? 'fail' : 'all'), [min, setMin] = useState(''), [max, setMax] = useState('')
  const [open, setOpen] = useState<Row>()
  const byId = useMemo(() => new Map(cases.map((c) => [c.id, c])), [cases])
  const rows = useMemo<Row[]>(() => results.flatMap((r) => { const tc = byId.get(r.testCaseId); return tc ? [{ ...r, tc, correctness: r.scores.find((s) => s.metric === 'correctness')?.value }] : [] }), [results, byId])
  const cats = [...new Set(cases.map((c) => c.category ?? 'Uncategorised'))]
  const mods = [...new Set(results.map((r) => r.modelId))]
  const filtered = rows.filter((r) => (model === 'all' || r.modelId === model) && (category === 'all' || (r.tc.category ?? 'Uncategorised') === category)
    && (status === 'all' || (status === 'pass' ? r.passed : status === 'error' ? !!r.error : !r.passed)) && (min === '' || (r.correctness ?? 0) >= Number(min) / 100) && (max === '' || (r.correctness ?? 0) <= Number(max) / 100))
  const mname = (id: string) => shortName(models.find((m) => m.id === id)?.displayName ?? id)
  const cols: ColumnDef<Row>[] = [
    { id: 'id', header: 'Case', accessorFn: (r) => r.testCaseId, cell: ({ row }) => <code className="font-mono text-xs">{row.original.testCaseId}</code> },
    { id: 'input', header: 'Question', accessorFn: (r) => r.tc.input, cell: ({ row }) => <span className="line-clamp-1 max-w-sm">{row.original.tc.input}</span> },
    { id: 'model', header: 'Model', accessorFn: (r) => mname(r.modelId) },
    { id: 'cat', header: 'Category', accessorFn: (r) => r.tc.category ?? '' },
    { id: 'score', header: 'Correctness', accessorFn: (r) => r.correctness ?? -1, cell: ({ row }) => pct(row.original.correctness) },
    { id: 'status', header: 'Status', accessorFn: (r) => (r.error ? 'error' : r.passed ? 'pass' : 'fail'), cell: ({ row }) => <Badge tone={row.original.error ? 'warning' : row.original.passed ? 'success' : 'danger'}>{row.original.error ? 'Error' : row.original.passed ? 'Pass' : 'Fail'}</Badge> },
    { id: 'lat', header: 'Latency', accessorFn: (r) => r.latencyMs, cell: ({ row }) => fmtMs(row.original.latencyMs) },
    { id: 'tok', header: 'Tokens', accessorFn: (r) => r.tokens, cell: ({ row }) => fmtNum(row.original.tokens) },
  ]
  return (
    <>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Select aria-label="Filter by model" className="w-44" value={model} onChange={(e) => setModel(e.target.value)}><option value="all">All models</option>{mods.map((m) => <option key={m} value={m}>{mname(m)}</option>)}</Select>
        <Select aria-label="Filter by category" className="w-44" value={category} onChange={(e) => setCategory(e.target.value)}><option value="all">All categories</option>{cats.map((c) => <option key={c}>{c}</option>)}</Select>
        {!failedOnly && <Select aria-label="Filter by status" className="w-32" value={status} onChange={(e) => setStatus(e.target.value)}><option value="all">All status</option><option value="pass">Pass</option><option value="fail">Fail</option><option value="error">Error</option></Select>}
        <Input aria-label="Minimum score percent" type="number" placeholder="Min %" className="w-24" value={min} onChange={(e) => setMin(e.target.value)} /><Input aria-label="Maximum score percent" type="number" placeholder="Max %" className="w-24" value={max} onChange={(e) => setMax(e.target.value)} />
      </div>
      <DataTable data={filtered} columns={cols} searchPlaceholder="Search questions..." onRowClick={setOpen} emptyTitle="No matching responses" />
      <ResponseDrawer open={!!open} onClose={() => setOpen(undefined)} result={open} testCase={open?.tc} models={models} siblings={open ? results.filter((r) => r.testCaseId === open.testCaseId) : []} />
    </>
  )
}
