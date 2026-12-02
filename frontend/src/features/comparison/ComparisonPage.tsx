import { Download } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useQueries } from '@tanstack/react-query'
import { Bar, BarChart, CartesianGrid, Legend, PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { ChartCard, COLORS, axis, grid, tooltipStyle } from '@/components/charts/theme'
import { PageHeader } from '@/components/common/PageHeader'
import { EmptyState, QueryState } from '@/components/common/states'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Checkbox } from '@/components/ui/form'
import { qk, useExperiments, useModels } from '@/hooks/queries'
import { cn } from '@/lib/cn'
import { categoryScores } from '@/lib/stats'
import { api } from '@/services/api'
import type { ModelStats } from '@/types'
import { downloadCsv, downloadJson } from '@/utils/download'
import { fmtMoney, fmtMs, fmtNum, pct } from '@/utils/format'
import { finished, shortName } from '../overview/derive'

type Priority = 'balanced' | 'quality' | 'speed' | 'cost'
interface Item extends ModelStats { label: string; expId: string }
const COLS: { key: keyof ModelStats; label: string; better: 'high' | 'low'; fmt: (n: number) => string }[] = [
  { key: 'correctness', label: 'Correctness', better: 'high', fmt: pct }, { key: 'relevance', label: 'Relevance', better: 'high', fmt: pct }, { key: 'completeness', label: 'Completeness', better: 'high', fmt: pct },
  { key: 'semantic', label: 'Semantic sim.', better: 'high', fmt: pct }, { key: 'faithfulness', label: 'Faithfulness', better: 'high', fmt: pct }, { key: 'passRate', label: 'Pass rate', better: 'high', fmt: pct },
  { key: 'avgLatencyMs', label: 'Avg latency', better: 'low', fmt: fmtMs }, { key: 'p95LatencyMs', label: 'P95 latency', better: 'low', fmt: fmtMs }, { key: 'tokens', label: 'Total tokens', better: 'low', fmt: fmtNum },
  { key: 'costUsd', label: 'Est. cost', better: 'low', fmt: fmtMoney }, { key: 'errorRate', label: 'Error rate', better: 'low', fmt: pct },
]
export default function ComparisonPage() {
  const ex = useExperiments(), models = useModels().data ?? []
  const [sel, setSel] = useState<string[]>(['exp_002']), [prio, setPrio] = useState<Priority>('balanced')
  const eligible = (ex.data ?? []).filter(finished)
  const first = eligible.find((e) => e.id === sel[0])
  const selected = eligible.filter((e) => sel.includes(e.id))
  const rq = useQueries({ queries: selected.map((e) => ({ queryKey: [...qk.experiments, e.id, 'results'], queryFn: () => api.experiments.results(e.id) })) })
  const cq = useQueries({ queries: selected.map((e) => ({ queryKey: [...qk.experiments, e.id, 'cases'], queryFn: () => api.experiments.cases(e.id) })) })
  const multi = selected.length > 1
  const name = (id: string) => shortName(models.find((m) => m.id === id)?.displayName ?? id)
  const items: Item[] = selected.flatMap((e) => (e.summary?.byModel ?? []).map((m) => ({ ...m, expId: e.id, label: multi ? `${name(m.modelId)} · ${e.id.replace('exp_', '#')}` : name(m.modelId) })))
  const order = useMemo(() => {
    const key = { balanced: undefined, quality: 'correctness', speed: 'avgLatencyMs', cost: 'costUsd' }[prio] as keyof ModelStats | undefined
    if (!key) return items
    const asc = prio !== 'quality'
    return [...items].sort((a, b) => (asc ? 1 : -1) * ((a[key] as number) - (b[key] as number)))
  }, [items, prio])
  const best = (key: keyof ModelStats, better: 'high' | 'low') => { const v = items.map((i) => i[key] as number | undefined).filter((x): x is number => x !== undefined); if (v.length < 2) return undefined; return better === 'high' ? Math.max(...v) : Math.min(...v) }
  const cats = useMemo(() => selected.flatMap((e, i) => { const r = rq[i]?.data, c = cq[i]?.data; return r && c ? categoryScores(r, c).map((x) => ({ ...x, label: multi ? `${name(x.modelId)} · ${e.id.replace('exp_', '#')}` : name(x.modelId) })) : [] }), [rq, cq, selected, multi, models]) // eslint-disable-line react-hooks/exhaustive-deps
  const catNames = [...new Set(cats.map((c) => c.category))], labels = items.map((i) => i.label)
  const bar = (k: keyof ModelStats, mult = 1, d = 1) => items.map((i) => ({ name: i.label, [k]: +((i[k] as number) * mult).toFixed(d) }))
  const radar = ['Correctness', 'Relevance', 'Completeness', 'Semantic', 'Pass rate'].map((dim, di) => { const k = (['correctness', 'relevance', 'completeness', 'semantic', 'passRate'] as const)[di]; return { dim, ...Object.fromEntries(items.map((i) => [i.label, +((i[k] as number) * 100).toFixed(1)])) } })
  const exportRows = items.map((i) => ({ model: i.label, ...Object.fromEntries(COLS.map((c) => [c.label, i[c.key] ?? '']))}))
  return (
    <>
      <PageHeader title="Model Comparison" description="Compare models across quality, latency, tokens and cost. Rankings reflect your chosen priority only; no model is declared universally best." actions={<><Button disabled={!items.length} onClick={() => downloadCsv('comparison.csv', exportRows)}><Download className="h-4 w-4" />CSV</Button><Button disabled={!items.length} onClick={() => downloadJson('comparison.json', items)}><Download className="h-4 w-4" />JSON</Button></>} />
      <QueryState isLoading={ex.isLoading} error={ex.error}>
        <Card className="mb-4"><CardHeader title="Experiments" description="Select one or more completed experiments. Only experiments on the same dataset are compatible." /><CardBody className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {eligible.map((e) => { const ok = !first || e.datasetId === first.datasetId; return (<label key={e.id} className={cn('flex items-start gap-2 rounded-md border p-2.5 text-sm', !ok && 'opacity-40')}><Checkbox className="mt-0.5" disabled={!ok} checked={sel.includes(e.id)} onChange={() => setSel(sel.includes(e.id) ? sel.filter((x) => x !== e.id) : [...sel, e.id])} /><span className="min-w-0"><span className="block truncate font-medium">{e.name}</span><span className="text-xs text-muted">{e.datasetId.replace('ds_', '')}@v{e.datasetVersion} · {e.modelIds.length} model(s)</span></span></label>) })}</CardBody></Card>
        {items.length === 0 ? <EmptyState title="Select an experiment" description="Choose at least one completed experiment to compare models." /> : (<>
          <div className="mb-3 flex items-center gap-2 text-sm"><span className="text-muted">Prioritise:</span>{(['balanced', 'quality', 'speed', 'cost'] as Priority[]).map((p) => <Button key={p} size="sm" variant={prio === p ? 'primary' : 'outline'} aria-pressed={prio === p} onClick={() => setPrio(p)}>{p[0].toUpperCase() + p.slice(1)}</Button>)}</div>
          <Card className="mb-4"><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="border-b bg-elevated/50 text-xs text-muted"><tr><th className="px-3 py-2">Model</th>{COLS.map((c) => <th key={c.key} className="whitespace-nowrap px-3 py-2 font-medium">{c.label}<span className="ml-1 opacity-60">{c.better === 'high' ? '↑' : '↓'}</span></th>)}</tr></thead>
            <tbody>{order.map((i) => (<tr key={i.label} className="border-b last:border-0"><td className="whitespace-nowrap px-3 py-2.5 font-medium">{i.label}</td>{COLS.map((c) => { const v = i[c.key] as number | undefined; const b = best(c.key, c.better); const isBest = v !== undefined && b !== undefined && v === b; return <td key={c.key} className={cn('whitespace-nowrap px-3 py-2.5 tabular-nums', isBest && 'font-semibold text-success')} title={isBest ? 'Best value for this metric' : undefined}>{v === undefined ? '—' : c.fmt(v)}</td> })}</tr>))}</tbody></table></div>
            <p className="border-t px-3 py-2 text-xs text-muted">Green marks the best value per column (higher is better for quality metrics, lower for latency, tokens, cost and error rate). Ordering follows the “{prio}” priority.</p></Card>
          <div className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Quality metrics" description="Grouped by model (%)"><BarChart data={items.map((i) => ({ name: i.label, Correctness: +(i.correctness * 100).toFixed(1), Relevance: +(i.relevance * 100).toFixed(1), Completeness: +(i.completeness * 100).toFixed(1), Semantic: +(i.semantic * 100).toFixed(1) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis domain={[0, 100]} {...axis} /><Tooltip {...tooltipStyle} /><Legend />{['Correctness', 'Relevance', 'Completeness', 'Semantic'].map((k, n) => <Bar key={k} dataKey={k} fill={COLORS[n]} radius={[2, 2, 0, 0]} />)}</BarChart></ChartCard>
            <ChartCard title="Multidimensional quality" description="Radar (%)"><RadarChart data={radar}><PolarGrid stroke="hsl(var(--border))" /><PolarAngleAxis dataKey="dim" tick={axis.tick} /><PolarRadiusAxis domain={[0, 100]} tick={axis.tick} />{items.map((i, n) => <Radar key={i.label} name={i.label} dataKey={i.label} stroke={COLORS[n % COLORS.length]} fill={COLORS[n % COLORS.length]} fillOpacity={0.15} />)}<Legend /><Tooltip {...tooltipStyle} /></RadarChart></ChartCard>
            <ChartCard title="Latency" description="Average and P95 (ms)"><BarChart data={items.map((i) => ({ name: i.label, Average: Math.round(i.avgLatencyMs), P95: Math.round(i.p95LatencyMs) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><Legend /><Bar dataKey="Average" fill={COLORS[4]} radius={[2, 2, 0, 0]} /><Bar dataKey="P95" fill={COLORS[2]} radius={[2, 2, 0, 0]} /></BarChart></ChartCard>
            <ChartCard title="Token usage" description="Total tokens"><BarChart data={bar('tokens', 1, 0)}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><Bar dataKey="tokens" fill={COLORS[5]} radius={[3, 3, 0, 0]} /></BarChart></ChartCard>
            <ChartCard title="Estimated cost" description="USD (mock pricing)"><BarChart data={bar('costUsd', 1, 4)}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><Bar dataKey="costUsd" fill={COLORS[2]} radius={[3, 3, 0, 0]} /></BarChart></ChartCard>
            <ChartCard title="Quality vs cost" description="Correctness (%) against estimated cost (USD)"><ScatterChart><CartesianGrid {...grid} /><XAxis type="number" dataKey="cost" name="Cost (USD)" {...axis} /><YAxis type="number" dataKey="quality" name="Correctness %" domain={[50, 100]} {...axis} /><ZAxis range={[90, 90]} /><Tooltip {...tooltipStyle} cursor={{ strokeDasharray: '3 3' }} /><Legend />{items.map((i, n) => <Scatter key={i.label} name={i.label} data={[{ cost: +i.costUsd.toFixed(4), quality: +(i.correctness * 100).toFixed(1) }]} fill={COLORS[n % COLORS.length]} />)}</ScatterChart></ChartCard>
            <ChartCard title="Pass / fail distribution" description="Responses per model"><BarChart data={items.map((i) => ({ name: i.label, Passed: Math.round(i.passRate * i.n), Failed: i.n - Math.round(i.passRate * i.n) }))}><CartesianGrid {...grid} /><XAxis dataKey="name" {...axis} /><YAxis {...axis} /><Tooltip {...tooltipStyle} /><Legend /><Bar dataKey="Passed" stackId="a" fill={COLORS[1]} /><Bar dataKey="Failed" stackId="a" fill={COLORS[3]} /></BarChart></ChartCard>
            <Card><CardHeader title="Category performance heatmap" description="Mean correctness (%) by category" /><CardBody className="overflow-x-auto"><table className="w-full text-xs"><thead><tr><th className="p-1.5 text-left font-medium text-muted">Category</th>{labels.map((l) => <th key={l} className="p-1.5 font-medium text-muted">{l}</th>)}</tr></thead>
              <tbody>{catNames.map((c) => (<tr key={c}><td className="p-1.5">{c}</td>{items.map((i) => { const v = cats.find((x) => x.category === c && x.label === i.label)?.score; return <td key={i.label} className="p-1"><div className="rounded px-2 py-1.5 text-center font-medium tabular-nums" style={v === undefined ? undefined : { background: `hsl(${Math.round(v * 120)} 55% 40% / 0.35)` }}>{v === undefined ? '—' : (v * 100).toFixed(0)}</div></td> })}</tr>))}</tbody></table></CardBody></Card>
          </div>
        </>)}
      </QueryState>
    </>
  )
}
