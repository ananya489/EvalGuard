import { zodResolver } from '@hookform/resolvers/zod'
import { CheckCircle2, Pencil, Plus, Trash2, XCircle } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useSearchParams } from 'react-router-dom'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { PageHeader } from '@/components/common/PageHeader'
import { REAL_MODE } from '@/components/common/ModeNotice'
import { gateCheck } from '@/services/api/httpApi'
import { useQuery } from '@tanstack/react-query'
import { EmptyState, QueryState } from '@/components/common/states'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Modal } from '@/components/ui/dialog'
import { Checkbox, Field, Input, Select } from '@/components/ui/form'
import { qk, useApiMutation, useBaselines, useExperiments, useGates, useProjects } from '@/hooks/queries'
import { evaluateGates } from '@/lib/gates'
import { gateSchema, GATE_META, showThreshold, type GateForm } from '@/schemas/gate'
import { api } from '@/services/api'
import { useUi } from '@/stores/ui'
import type { GateMetric, QualityGate } from '@/types'

const YAML = `# Needs EVALGUARD_URL (variable), EVALGUARD_API_KEY (secret: a read key for the project)
# and a completed EXPERIMENT_ID.
name: evalguard-quality-gate
on: [pull_request]
jobs:
  evaluate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      # EXPERIMENT_ID: a completed experiment (for example a rerun submitted earlier in the pipeline)
      - name: Enforce quality gates
        run: |
          curl --fail-with-body -X POST \\
            -H "Authorization: Bearer $EVALGUARD_API_KEY" \\
            "$EVALGUARD_URL/api/v1/experiments/$EXPERIMENT_ID/gate-check?strict=true"`
function GateDialog({ open, onOpenChange, gate, projectId, onSubmit }: { open: boolean; onOpenChange: (o: boolean) => void; gate?: QualityGate; projectId: string; onSubmit: (g: Omit<QualityGate, 'id'>) => void }) {
  const projects = useProjects().data ?? []
  const f = useForm<GateForm>({ resolver: zodResolver(gateSchema), defaultValues: { name: '', projectId, metric: 'correctness_min', threshold: 85, enabled: true } })
  useEffect(() => { if (open) f.reset(gate ? { name: gate.name, projectId: gate.projectId, metric: gate.metric, threshold: GATE_META[gate.metric].percent ? +(gate.threshold * 100).toFixed(2) : gate.threshold, enabled: gate.enabled } : { name: '', projectId: projectId === 'all' ? '' : projectId, metric: 'correctness_min', threshold: 85, enabled: true }) }, [open, gate, projectId, f])
  const m = f.watch('metric'), e = f.formState.errors
  return (
    <Modal open={open} onOpenChange={onOpenChange} title={gate ? 'Edit rule' : 'Create rule'} footer={<><Button onClick={() => onOpenChange(false)}>Cancel</Button><Button variant="primary" onClick={f.handleSubmit((v) => { onSubmit({ name: v.name, projectId: v.projectId, metric: v.metric, enabled: v.enabled, threshold: GATE_META[v.metric].percent ? v.threshold / 100 : v.threshold }); onOpenChange(false) })}>Save rule</Button></>}>
      <form className="space-y-4" onSubmit={(ev) => ev.preventDefault()}>
        <Field label="Rule name" htmlFor="g-name" error={e.name?.message}><Input id="g-name" {...f.register('name')} /></Field>
        <Field label="Target project" htmlFor="g-proj" error={e.projectId?.message}><Select id="g-proj" {...f.register('projectId')}><option value="">Select...</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
        <Field label="Condition" htmlFor="g-metric"><Select id="g-metric" {...f.register('metric')}>{(Object.keys(GATE_META) as GateMetric[]).map((k) => <option key={k} value={k}>{GATE_META[k].label}</option>)}</Select></Field>
        <Field label={`Threshold (${GATE_META[m].unit})`} htmlFor="g-thr" error={e.threshold?.message}><Input id="g-thr" type="number" step="any" {...f.register('threshold', { valueAsNumber: true })} /></Field>
        <label className="flex items-center gap-2 text-sm"><Checkbox {...f.register('enabled')} />Enabled</label>
      </form>
    </Modal>
  )
}
export default function QualityGatesPage() {
  const [sp, setSp] = useSearchParams()
  const scoped = useUi((s) => s.projectId)
  const gates = useGates(), projects = useProjects().data ?? [], expsQ = useExperiments(), baselinesQ = useBaselines()
  const exps = useMemo(() => expsQ.data ?? [], [expsQ.data]), baselines = useMemo(() => baselinesQ.data ?? [], [baselinesQ.data])
  const [dlg, setDlg] = useState<{ open: boolean; gate?: QualityGate }>({ open: false }), [del, setDel] = useState<QualityGate>(), [testId, setTestId] = useState(REAL_MODE ? '' : 'exp_004')
  useEffect(() => { if (sp.get('new')) { setDlg({ open: true }); setSp({}, { replace: true }) } }, [sp, setSp])
  const create = useApiMutation(api.qualityGates.create, [qk.gates], 'Rule created')
  const update = useApiMutation((a: { id: string; p: Partial<QualityGate> }) => api.qualityGates.update(a.id, a.p), [qk.gates], 'Rule updated')
  const remove = useApiMutation(api.qualityGates.remove, [qk.gates], 'Rule deleted')
  const list = (gates.data ?? []).filter((g) => scoped === 'all' || g.projectId === scoped)
  const exp = exps.find((e) => e.id === testId)
  // Real mode: the backend evaluates gates (pass rate, p95 latency and baselines live there).
  const serverCheck = useQuery({ queryKey: [...qk.gates, 'check', exp?.id], queryFn: () => gateCheck(exp!.id, exp!.projectId), enabled: REAL_MODE && exp?.status === 'completed' })
  const results = useMemo(() => {
    if (REAL_MODE) return serverCheck.data ?? []
    if (!exp?.summary) return []
    const baseExp = exps.find((e) => e.id === baselines.find((b) => b.projectId === exp.projectId)?.experimentId)
    return evaluateGates((gates.data ?? []).filter((g) => g.projectId === exp.projectId), { correctness: exp.summary.correctness, passRate: exp.summary.passRate, avgLatencyMs: exp.summary.avgLatencyMs, errorRate: exp.summary.errorRate, costUsd: exp.summary.costUsd, baselineCorrectness: baseExp?.summary?.correctness })
  }, [exp, exps, baselines, gates.data, serverCheck.data])
  const fmtActual = (m: GateMetric, v: number | null) => (v === null ? 'n/a' : GATE_META[m].percent ? `${(v * 100).toFixed(1)}%` : `${v.toFixed(m === 'cost_max_usd' ? 4 : 1)} ${GATE_META[m].unit}`)
  return (
    <>
      <PageHeader title="Quality Gates" description="Acceptance criteria evaluated against experiment results." actions={<Button variant="primary" onClick={() => setDlg({ open: true })}><Plus className="h-4 w-4" />New rule</Button>} />
      <QueryState isLoading={gates.isLoading} error={gates.error} refetch={() => void gates.refetch()}>
        {list.length === 0 ? <EmptyState title="No rules" description="Create a rule to define acceptance criteria." /> : (
          <div className="space-y-4">{projects.filter((p) => list.some((g) => g.projectId === p.id)).map((p) => (
            <Card key={p.id}><CardHeader title={p.name} /><CardBody className="space-y-2">{list.filter((g) => g.projectId === p.id).map((g) => (
              <div key={g.id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border px-3 py-2"><div><div className="text-sm font-medium">{g.name}</div><div className="text-xs text-muted">{GATE_META[g.metric].label}: <b className="text-fg">{showThreshold(g.metric, g.threshold)}</b></div></div>
                <div className="flex items-center gap-1"><label className="mr-2 flex items-center gap-1.5 text-xs"><Checkbox checked={g.enabled} onChange={(ev) => update.mutate({ id: g.id, p: { enabled: ev.target.checked } })} aria-label={`Enable ${g.name}`} />{g.enabled ? 'Enabled' : 'Disabled'}</label>
                  <Button size="icon" variant="ghost" aria-label={`Edit ${g.name}`} onClick={() => setDlg({ open: true, gate: g })}><Pencil className="h-3.5 w-3.5" /></Button><Button size="icon" variant="ghost" aria-label={`Delete ${g.name}`} onClick={() => setDel(g)}><Trash2 className="h-3.5 w-3.5 text-danger" /></Button></div></div>))}</CardBody></Card>))}</div>)}
        <Card className="mt-4"><CardHeader title="Test rules against an experiment" description="Enabled rules of the experiment's project are evaluated; regression rules use the project baseline." /><CardBody className="space-y-3">
          <Select aria-label="Experiment to test" className="max-w-md" value={testId} onChange={(e) => setTestId(e.target.value)}>{exps.filter((e) => e.summary).map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</Select>
          {results.length === 0 ? <p className="text-sm text-muted">No enabled rules for this experiment's project.</p> : (<>
            <div className="flex items-center gap-2 text-sm font-medium">{results.every((r) => r.passed) ? <Badge tone="success">All gates passed</Badge> : <Badge tone="danger">{results.filter((r) => !r.passed).length} gate(s) failed</Badge>}</div>
            {results.map((r) => (<div key={r.gate.id} className="flex items-start gap-2 rounded-md border p-2.5 text-sm">{r.passed ? <CheckCircle2 className="mt-0.5 h-4 w-4 text-success" /> : <XCircle className="mt-0.5 h-4 w-4 text-danger" />}<div><div className="font-medium">{r.gate.name}</div><div className="text-xs text-muted">Actual {fmtActual(r.gate.metric, r.actual)} vs threshold {showThreshold(r.gate.metric, r.gate.threshold)}{r.actual === null && ` — ${r.reason}`}</div></div></div>))}</>)}
        </CardBody></Card>
        <Card className="mt-4"><CardHeader title="GitHub Actions" description="Fails the job (HTTP 412) when any enabled gate fails for the experiment." /><CardBody><pre className="overflow-auto rounded-md border bg-bg p-3 font-mono text-xs">{YAML}</pre></CardBody></Card>
      </QueryState>
      <GateDialog open={dlg.open} onOpenChange={(o) => setDlg((d) => ({ ...d, open: o }))} gate={dlg.gate} projectId={scoped} onSubmit={(g) => (dlg.gate ? update.mutate({ id: dlg.gate.id, p: g }) : create.mutate(g))} />
      <ConfirmDialog open={!!del} onOpenChange={(o) => !o && setDel(undefined)} title="Delete rule" description={`Delete "${del?.name}"?`} onConfirm={() => del && remove.mutate(del.id)} />
    </>
  )
}
