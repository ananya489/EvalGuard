import { AlertTriangle } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ExecutionBadge, ProviderBadge, StatusBadge } from '@/components/common/badges'
import { PageHeader } from '@/components/common/PageHeader'
import { Stepper } from '@/components/common/Stepper'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Checkbox, Field, Input, Select, Textarea } from '@/components/ui/form'
import { useCreateExperiment, useDatasetCases, useDatasets, useDatasetVersions, useModels, useProjects } from '@/hooks/queries'
import { DEFAULT_PROFILE, PROFILES } from '@/mocks/seed'
import { detailsSchema, settingsSchema } from '@/schemas/experiment'
import { fmtMoney, fmtNum } from '@/utils/format'
import { CATEGORIES, DEFAULT_METRICS as ALL_DEFAULT_METRICS, METRICS as ALL_METRICS } from './metrics'
import { REAL_MODE } from '@/components/common/ModeNotice'
import { BACKEND_SUPPORTED_UI_METRICS, OPERATIONAL_METRICS } from '@/services/api/backend'

// In real mode only offer metrics the backend scores (operational ones are always measured).
const METRICS = REAL_MODE ? ALL_METRICS.filter((m) => BACKEND_SUPPORTED_UI_METRICS.has(m.key) || OPERATIONAL_METRICS.has(m.key)) : ALL_METRICS
const DEFAULT_METRICS = REAL_MODE ? ALL_DEFAULT_METRICS.filter((k) => METRICS.some((m) => m.key === k)) : ALL_DEFAULT_METRICS

const STEPS = ['Details', 'Dataset', 'Models', 'Metrics', 'Execution', 'Review & run']
const num = (v: string) => (v.trim() === '' ? NaN : Number(v))
export default function ExperimentWizardPage() {
  const nav = useNavigate()
  const projects = useProjects().data ?? [], datasets = useDatasets().data ?? [], models = useModels().data ?? []
  const create = useCreateExperiment()
  const [step, setStep] = useState(0), [touched, setTouched] = useState(false)
  const [name, setName] = useState(''), [description, setDescription] = useState(''), [projectId, setProjectId] = useState('')
  const [datasetId, setDatasetId] = useState(''), [version, setVersion] = useState(0), [picked, setPicked] = useState<Set<string> | 'all'>('all')
  const [modelIds, setModelIds] = useState<string[]>([]), [prompt, setPrompt] = useState(''), [sys, setSys] = useState('')
  const [metrics, setMetrics] = useState<Set<string>>(new Set(DEFAULT_METRICS)), [thr, setThr] = useState<Record<string, number>>(Object.fromEntries(METRICS.filter((m) => m.threshold).map((m) => [m.key, m.threshold!.default])))
  const [conc, setConc] = useState('4'), [retries, setRetries] = useState('2'), [timeout, setTimeoutS] = useState('30'), [judge, setJudge] = useState(''), [budget, setBudget] = useState('')
  const versionsQ = useDatasetVersions(datasetId)
  const versions = useMemo(() => versionsQ.data ?? [], [versionsQ.data])
  const cases = useDatasetCases(datasetId, version).data ?? []
  useEffect(() => { if (versions.length && !versions.some((v) => v.version === version)) setVersion(versions[0].version) }, [versions, version])
  const hasContext = cases.some((c) => !!c.context)
  const selectedCases = picked === 'all' ? cases : cases.filter((c) => picked.has(c.id))
  const judgeMetrics = METRICS.filter((m) => m.judge && metrics.has(m.key))
  const tasks = selectedCases.length * modelIds.length
  const judgeReq = judge ? tasks * judgeMetrics.length : undefined
  const estCost = modelIds.reduce((a, id) => a + (selectedCases.length * (PROFILES[id] ?? DEFAULT_PROFILE).tokens / 1000) * (PROFILES[id] ?? DEFAULT_PROFILE).costPer1k, 0)
  const details = detailsSchema.safeParse({ name, projectId, description })
  const settings = settingsSchema.safeParse({ concurrency: num(conc), maxRetries: num(retries), timeoutSec: num(timeout), budgetUsd: budget === '' ? undefined : num(budget) })
  const errs = (r: typeof details | typeof settings) => (r.success ? {} : Object.fromEntries(r.error.issues.map((i) => [String(i.path[0]), i.message]))) as Record<string, string>
  const dErr = touched ? errs(details) : {}, sErr = touched ? errs(settings) : {}
  const judgeNeeded = judgeMetrics.length > 0 && !judge
  const valid = [details.success, datasetId !== '' && selectedCases.length > 0, modelIds.length > 0, metrics.size > 0, settings.success && !judgeNeeded, true][step]
  const next = () => { setTouched(true); if (valid) { setStep(step + 1); setTouched(false) } }
  const toggle = <T,>(set: Set<T>, v: T) => { const n = new Set(set); if (n.has(v)) n.delete(v); else n.add(v); return n }
  const projectDatasets = datasets.filter((d) => !projectId || d.projectId === projectId)
  const run = () => {
    if (!details.success || !settings.success) return
    const thresholds = Object.fromEntries([...metrics].filter((k) => thr[k] !== undefined).map((k) => [k, thr[k]]))
    create.mutate({ name: name.trim(), description: [description, prompt && `Prompt override: ${prompt}`, sys && `System override: ${sys}`].filter(Boolean).join('\n') || undefined, projectId, datasetId, datasetVersion: version, modelIds, caseIds: selectedCases.map((c) => c.id), metrics: [...metrics], thresholds, settings: { ...settings.data, judgeModelId: judge || undefined } }, { onSuccess: (e) => nav(`/experiments/${e.id}/live`) })
  }
  const pickAll = picked === 'all'
  return (
    <>
      <PageHeader title="New experiment" description={REAL_MODE ? 'Configure an evaluation run. It is submitted to the job queue and executed by background workers against the selected models.' : 'Configure a simulated evaluation run. No real model requests are made.'} />
      <Stepper steps={STEPS} current={step} />
      <Card><CardBody className="space-y-4">
        {step === 0 && (<div className="max-w-xl space-y-4">
          <Field label="Experiment name" htmlFor="x-name" error={dErr.name}><Input id="x-name" value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Field label="Project" htmlFor="x-proj" error={dErr.projectId}><Select id="x-proj" value={projectId} onChange={(e) => { setProjectId(e.target.value); setDatasetId('') }}><option value="">Select a project...</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field>
          <Field label="Description (optional)" htmlFor="x-desc"><Textarea id="x-desc" value={description} onChange={(e) => setDescription(e.target.value)} /></Field></div>)}
        {step === 1 && (<div className="space-y-4">
          <div className="grid max-w-xl gap-4 sm:grid-cols-2"><Field label="Dataset" htmlFor="x-ds"><Select id="x-ds" value={datasetId} onChange={(e) => { setDatasetId(e.target.value); setPicked('all'); setVersion(0) }}><option value="">Select a dataset...</option>{projectDatasets.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</Select></Field>
            <Field label="Version" htmlFor="x-ver"><Select id="x-ver" value={version} onChange={(e) => { setVersion(Number(e.target.value)); setPicked('all') }} disabled={!datasetId}>{versions.map((v) => <option key={v.id} value={v.version}>v{v.version} ({v.testCaseCount} cases)</option>)}</Select></Field></div>
          {datasetId && (<><div className="flex items-center justify-between text-sm"><span><b>{fmtNum(selectedCases.length)}</b> of {fmtNum(cases.length)} test cases selected</span>
            <span className="flex gap-2"><Button size="sm" onClick={() => setPicked('all')}>Select all</Button><Button size="sm" onClick={() => setPicked(new Set())}>Clear</Button></span></div>
            {selectedCases.length === 0 && touched && <p role="alert" className="text-xs text-danger">Select at least one test case.</p>}
            <div className="max-h-80 overflow-auto rounded-md border"><table className="w-full text-xs"><thead className="sticky top-0 bg-elevated text-muted"><tr><th className="w-8 px-2 py-1.5" /><th className="px-2 py-1.5 text-left">ID</th><th className="px-2 py-1.5 text-left">Input</th><th className="px-2 py-1.5 text-left">Expected</th></tr></thead>
              <tbody>{cases.slice(0, 100).map((c) => (<tr key={c.id} className="border-t"><td className="px-2 py-1.5"><Checkbox aria-label={`Select ${c.id}`} checked={pickAll || picked.has(c.id)} onChange={() => setPicked(pickAll ? new Set(cases.filter((x) => x.id !== c.id).map((x) => x.id)) : toggle(picked, c.id))} /></td><td className="px-2 py-1.5 font-mono">{c.id}</td><td className="max-w-xs truncate px-2 py-1.5">{c.input}</td><td className="max-w-xs truncate px-2 py-1.5 text-muted">{c.expected_output}</td></tr>))}</tbody></table></div>
            {cases.length > 100 && <p className="text-xs text-muted">Showing the first 100 rows. Select all / Clear apply to every case.</p>}</>)}
        </div>)}
        {step === 2 && (<div className="space-y-4">
          <div className="grid gap-3 md:grid-cols-2">{models.map((m) => { const on = modelIds.includes(m.id); return (
            <label key={m.id} className={`flex cursor-pointer gap-3 rounded-lg border p-3 ${on ? 'border-primary bg-primary/5' : ''}`}>
              <Checkbox className="mt-1" checked={on} onChange={() => setModelIds(on ? modelIds.filter((x) => x !== m.id) : [...modelIds, m.id])} aria-label={`Select ${m.displayName}`} />
              <div className="min-w-0 flex-1 space-y-1.5"><div className="flex items-center justify-between gap-2"><span className="font-medium">{m.displayName}</span><StatusBadge status={m.status} /></div>
                <code className="block truncate font-mono text-xs text-muted">{m.modelId}</code><div className="flex flex-wrap gap-1.5"><ProviderBadge provider={m.provider} /><ExecutionBadge execution={m.execution} /></div>
                <div className="text-xs text-muted">temp {m.temperature} · max {m.maxOutputTokens} tokens · timeout {m.timeoutSec}s</div>
                {on && m.status === 'failed' && <div className="flex items-center gap-1 text-xs text-warning"><AlertTriangle className="h-3 w-3" />Last connection test failed</div>}</div></label>) })}</div>
          {touched && modelIds.length === 0 && <p role="alert" className="text-xs text-danger">Select at least one model.</p>}
          <div className="grid gap-4 md:grid-cols-2"><Field label="Prompt template override (optional)" htmlFor="x-prompt" hint="Applies to all selected models"><Textarea id="x-prompt" value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Answer concisely: {{input}}" /></Field>
            <Field label="System prompt override (optional)" htmlFor="x-sys"><Textarea id="x-sys" value={sys} onChange={(e) => setSys(e.target.value)} /></Field></div>
        </div>)}
        {step === 3 && (<div className="space-y-5">
          {CATEGORIES.map((cat) => (<div key={cat}><h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted">{cat}</h4><div className="grid gap-2 md:grid-cols-2">
            {METRICS.filter((m) => m.category === cat).map((m) => { const blocked = !!m.requiresContext && !hasContext; const on = metrics.has(m.key) && !blocked; return (
              <div key={m.key} className={`rounded-md border p-3 ${blocked ? 'opacity-60' : ''}`}><label className="flex items-start gap-2"><Checkbox className="mt-0.5" disabled={blocked} checked={on} onChange={() => setMetrics(toggle(metrics, m.key))} /><span className="min-w-0 flex-1"><span className="block text-sm font-medium">{m.label}</span><span className="block text-xs text-muted">{blocked ? 'Unavailable: the selected dataset has no context field.' : m.description}</span></span></label>
                {on && m.threshold && <div className="mt-2 flex items-center gap-2 pl-6"><label htmlFor={`t-${m.key}`} className="text-xs text-muted">Threshold ({m.threshold.unit})</label><Input id={`t-${m.key}`} type="number" step={m.threshold.step} className="h-7 w-24" value={thr[m.key] ?? ''} onChange={(e) => setThr({ ...thr, [m.key]: Number(e.target.value) })} /></div>}</div>) })}</div></div>))}
        </div>)}
        {step === 4 && (<div className="grid max-w-2xl gap-4 sm:grid-cols-2">
          <Field label="Concurrency" htmlFor="e-conc" error={sErr.concurrency}><Input id="e-conc" type="number" value={conc} onChange={(e) => setConc(e.target.value)} /></Field>
          <Field label="Maximum retries" htmlFor="e-ret" error={sErr.maxRetries}><Input id="e-ret" type="number" value={retries} onChange={(e) => setRetries(e.target.value)} /></Field>
          <Field label="Request timeout (seconds)" htmlFor="e-to" error={sErr.timeoutSec}><Input id="e-to" type="number" value={timeout} onChange={(e) => setTimeoutS(e.target.value)} /></Field>
          <Field label="Cost budget, USD (optional)" htmlFor="e-bud" error={sErr.budgetUsd}><Input id="e-bud" type="number" step="0.01" value={budget} onChange={(e) => setBudget(e.target.value)} /></Field>
          <div className="sm:col-span-2"><Field label={`Judge model${judgeMetrics.length ? ' (required)' : ''}`} htmlFor="e-judge" error={touched && judgeNeeded ? 'Select a judge model for the LLM-as-a-Judge metrics.' : undefined} hint="Used for LLM-as-a-Judge metrics"><Select id="e-judge" value={judge} onChange={(e) => setJudge(e.target.value)}><option value="">None</option>{models.map((m) => <option key={m.id} value={m.id}>{m.displayName}</option>)}</Select></Field></div>
        </div>)}
        {step === 5 && (<div className="grid gap-4 lg:grid-cols-2">
          <Card><CardHeader title="Configuration" /><CardBody className="space-y-1.5 text-sm">
            <div><span className="text-muted">Name:</span> {name}</div><div><span className="text-muted">Project:</span> {projects.find((p) => p.id === projectId)?.name}</div>
            <div><span className="text-muted">Dataset:</span> {datasets.find((d) => d.id === datasetId)?.name} <code className="font-mono text-xs">v{version}</code></div>
            <div><span className="text-muted">Models:</span> {modelIds.map((id) => models.find((m) => m.id === id)?.displayName).join(', ')}</div>
            <div><span className="text-muted">Execution:</span> concurrency {conc}, {retries} retries, {timeout}s timeout{budget && `, budget ${fmtMoney(Number(budget))}`}</div>
            <div className="flex flex-wrap gap-1 pt-1">{[...metrics].map((k) => <Badge key={k}>{METRICS.find((m) => m.key === k)?.label}</Badge>)}</div></CardBody></Card>
          <Card><CardHeader title="Estimated workload" /><CardBody className="space-y-2 text-sm">
            <div className="rounded-md bg-elevated p-3"><div className="text-xs text-muted">Total inference tasks = test cases x model configurations</div><div className="mt-1 text-lg font-semibold">{fmtNum(selectedCases.length)} x {modelIds.length} = {fmtNum(tasks)}</div></div>
            <div><span className="text-muted">Judge requests (est.):</span> {judgeReq === undefined ? 'n/a (no judge model)' : `${fmtNum(judgeReq)} (${judgeMetrics.length} judge metric${judgeMetrics.length === 1 ? '' : 's'} per task)`}</div>
            <div><span className="text-muted">Estimated cost (mock pricing):</span> {fmtMoney(estCost)}</div>
            {budget && estCost > Number(budget) && <p className="flex items-center gap-1 text-warning"><AlertTriangle className="h-3.5 w-3.5" />Estimate exceeds the cost budget.</p>}
            <p className="text-xs text-muted">{REAL_MODE ? 'All test cases in the selected dataset version are evaluated; thresholds are kept for display only until quality gates arrive in Module 12.' : 'Execution is simulated; no real model inference or API calls are made.'}</p></CardBody></Card>
        </div>)}
        <div className="flex justify-between border-t pt-4">
          <Button disabled={step === 0} onClick={() => setStep(step - 1)}>Back</Button>
          {step < 5 ? <Button variant="primary" onClick={next}>Continue</Button> : <Button variant="primary" disabled={create.isPending} onClick={run}>Run experiment</Button>}
        </div>
      </CardBody></Card>
    </>
  )
}
