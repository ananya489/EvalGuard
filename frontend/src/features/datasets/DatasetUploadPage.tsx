import { Download } from 'lucide-react'
import { useMemo, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { FileDrop } from '@/components/common/FileDrop'
import { PageHeader } from '@/components/common/PageHeader'
import { Stepper } from '@/components/common/Stepper'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Field, Input, Select } from '@/components/ui/form'
import { qk, useApiMutation, useDatasets, useProjects } from '@/hooks/queries'
import { MAX_FILE_BYTES, validateRecords } from '@/lib/datasetValidation'
import { api } from '@/services/api'
import { downloadCsv, downloadJson } from '@/utils/download'
import { fmtNum } from '@/utils/format'
import { FIELDS, parseDatasetFile, SAMPLE_ROWS, type ParsedFile } from './parse'

const STEPS = ['Select dataset', 'Upload file', 'Map columns', 'Validate', 'Confirm']
export default function DatasetUploadPage() {
  const nav = useNavigate(), [sp] = useSearchParams()
  const projects = useProjects().data ?? [], datasets = useDatasets().data ?? []
  const [step, setStep] = useState(0), [mode, setMode] = useState<'new' | 'existing'>(sp.get('dataset') ? 'existing' : 'new')
  const [datasetId, setDatasetId] = useState(sp.get('dataset') ?? ''), [name, setName] = useState(''), [projectId, setProjectId] = useState(''), [note, setNote] = useState('')
  const [parsed, setParsed] = useState<ParsedFile>(), [fileName, setFileName] = useState(''), [parseErr, setParseErr] = useState<string>()
  const [mapping, setMapping] = useState<Record<string, string>>({})
  const createM = useApiMutation(api.datasets.create, [qk.datasets, qk.projects], 'Dataset saved')
  const verM = useApiMutation((a: { id: string; cases: ReturnType<typeof validateRecords>['valid']; total: number }) => api.datasets.addVersion(a.id, { cases: a.cases, totalRecords: a.total, note }), [qk.datasets], 'New dataset version saved')
  const mapped = useMemo(() => (parsed ? parsed.rows.map((r) => Object.fromEntries(FIELDS.map((f) => [f.key, mapping[f.key] ? r[mapping[f.key]] : undefined]))) : []), [parsed, mapping])
  const report = useMemo(() => validateRecords(mapped), [mapped])
  const onFile = async (f: File) => {
    try { const p = await parseDatasetFile(f); setParsed(p); setFileName(f.name); setParseErr(undefined)
      setMapping(Object.fromEntries(FIELDS.map((x) => [x.key, p.columns.find((c) => c.toLowerCase().replace(/[\s-]/g, '_') === x.key) ?? '']))) }
    catch (e) { setParsed(undefined); setParseErr((e as Error).message) }
  }
  const canNext = [mode === 'existing' ? !!datasetId : name.trim().length >= 2 && !!projectId, !!parsed, FIELDS.filter((f) => f.required).every((f) => mapping[f.key]), report.valid.length > 0, true][step]
  const save = () => {
    const done = () => nav(mode === 'existing' ? `/datasets/${datasetId}` : '/datasets')
    if (mode === 'existing') verM.mutate({ id: datasetId, cases: report.valid, total: report.total }, { onSuccess: done })
    else createM.mutate({ projectId, name: name.trim(), format: parsed!.format, cases: report.valid, totalRecords: report.total, note }, { onSuccess: done })
  }
  return (
    <>
      <PageHeader title="Upload dataset" description="Parse, map and validate a CSV or JSON file, then save it as a dataset version." />
      <Stepper steps={STEPS} current={step} />
      <Card><CardBody className="space-y-4">
        {step === 0 && (<div className="max-w-xl space-y-4">
          <div className="flex gap-2"><Button variant={mode === 'new' ? 'primary' : 'outline'} onClick={() => setMode('new')}>Create new dataset</Button><Button variant={mode === 'existing' ? 'primary' : 'outline'} onClick={() => setMode('existing')}>New version of existing</Button></div>
          {mode === 'new' ? (<><Field label="Dataset name" htmlFor="d-name"><Input id="d-name" value={name} onChange={(e) => setName(e.target.value)} /></Field>
            <Field label="Project" htmlFor="d-proj"><Select id="d-proj" value={projectId} onChange={(e) => setProjectId(e.target.value)}><option value="">Select a project...</option>{projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</Select></Field></>)
            : <Field label="Dataset" htmlFor="d-ex"><Select id="d-ex" value={datasetId} onChange={(e) => setDatasetId(e.target.value)}><option value="">Select a dataset...</option>{datasets.map((d) => <option key={d.id} value={d.id}>{d.name} (v{d.currentVersion})</option>)}</Select></Field>}
        </div>)}
        {step === 1 && (<div className="space-y-4">
          <FileDrop accept=".csv,.json" maxBytes={MAX_FILE_BYTES} onFile={(f) => void onFile(f)} hint="CSV or JSON, up to 10 MB" />
          {parseErr && <p role="alert" className="text-sm text-danger">{parseErr}</p>}
          {parsed && <p className="text-sm">Parsed <b>{fileName}</b>: {fmtNum(parsed.rows.length)} records, {parsed.columns.length} columns.</p>}
          <div className="flex flex-wrap gap-2"><Button size="sm" onClick={() => downloadCsv('evalguard-sample.csv', SAMPLE_ROWS)}><Download className="h-3.5 w-3.5" />Sample CSV</Button><Button size="sm" onClick={() => downloadJson('evalguard-sample.json', SAMPLE_ROWS)}><Download className="h-3.5 w-3.5" />Sample JSON</Button></div>
        </div>)}
        {step === 2 && parsed && (<div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">{FIELDS.map((f) => (<Field key={f.key} label={`${f.key}${f.required ? ' *' : ' (optional)'}`} htmlFor={`map-${f.key}`}><Select id={`map-${f.key}`} value={mapping[f.key] ?? ''} onChange={(e) => setMapping({ ...mapping, [f.key]: e.target.value })}><option value="">{f.required ? 'Select column...' : 'None'}</option>{parsed.columns.map((c) => <option key={c} value={c}>{c}</option>)}</Select></Field>))}</div>
          <div className="overflow-x-auto rounded-md border"><table className="w-full text-xs"><thead className="bg-elevated/50 text-muted"><tr>{FIELDS.map((f) => <th key={f.key} className="px-2 py-1.5 text-left font-medium">{f.key}</th>)}</tr></thead>
            <tbody>{mapped.slice(0, 5).map((r, i) => (<tr key={i} className="border-t">{FIELDS.map((f) => <td key={f.key} className="max-w-[220px] truncate px-2 py-1.5">{r[f.key] === undefined ? <span className="text-muted">-</span> : String(typeof r[f.key] === 'object' ? JSON.stringify(r[f.key]) : r[f.key])}</td>)}</tr>))}</tbody></table></div>
          <p className="text-xs text-muted">Previewing first 5 of {fmtNum(parsed.rows.length)} records.</p>
        </div>)}
        {step === 3 && (<div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">{[['Total records', report.total, 'neutral'], ['Valid', report.valid.length, 'success'], ['Invalid', report.invalidRows.length, report.invalidRows.length ? 'danger' : 'neutral'], ['Missing required', report.missingRequired, report.missingRequired ? 'warning' : 'neutral'], ['Duplicates', report.duplicates, report.duplicates ? 'warning' : 'neutral']].map(([l, v, t]) => (<div key={l as string} className="rounded-md border p-3"><div className="text-xs text-muted">{l}</div><div className="mt-1 text-xl font-semibold tabular-nums">{fmtNum(v as number)}</div><Badge tone={t as 'neutral'} className="mt-1">{t === 'neutral' ? 'OK' : t === 'success' ? 'Accepted' : 'Needs attention'}</Badge></div>))}</div>
          {report.issues.length > 0 ? (<div><h4 className="mb-2 text-sm font-medium">Validation errors ({report.issues.length})</h4><div className="max-h-64 overflow-auto rounded-md border"><table className="w-full text-xs"><thead className="sticky top-0 bg-elevated text-muted"><tr><th className="px-2 py-1.5 text-left">Row</th><th className="px-2 py-1.5 text-left">Type</th><th className="px-2 py-1.5 text-left">Detail</th></tr></thead><tbody>{report.issues.map((i, k) => <tr key={k} className="border-t"><td className="px-2 py-1.5 font-mono">{i.row}</td><td className="px-2 py-1.5">{i.kind.replace(/_/g, ' ')}</td><td className="px-2 py-1.5">{i.message}</td></tr>)}</tbody></table></div>
            <p className="mt-2 text-xs text-muted">Invalid records are listed above and excluded from the saved version; none are dropped silently.</p></div>) : <p className="text-sm text-success">All records passed validation.</p>}
          {report.valid.length === 0 && <p role="alert" className="text-sm text-danger">No valid records. Go back and fix the column mapping or the file.</p>}
        </div>)}
        {step === 4 && (<div className="max-w-xl space-y-4"><Card><CardHeader title="Summary" /><CardBody className="space-y-1 text-sm">
          <div>Target: <b>{mode === 'existing' ? datasets.find((d) => d.id === datasetId)?.name : name}</b>{mode === 'existing' ? ' (new version)' : ' (new dataset)'}</div>
          <div>File: {fileName}</div><div>Saving <b>{fmtNum(report.valid.length)}</b> valid of {fmtNum(report.total)} records; {fmtNum(report.total - report.valid.length)} excluded.</div>
          {report.valid.length > 500 && <div className="text-warning">Mock storage keeps the first 500 cases per version in the browser; the count above is preserved.</div>}</CardBody></Card>
          <Field label="Version note (optional)" htmlFor="v-note"><Input id="v-note" value={note} onChange={(e) => setNote(e.target.value)} /></Field></div>)}
        <div className="flex justify-between border-t pt-4">
          <Button disabled={step === 0} onClick={() => setStep(step - 1)}>Back</Button>
          {step < 4 ? <Button variant="primary" disabled={!canNext} onClick={() => setStep(step + 1)}>Continue</Button> : <Button variant="primary" disabled={createM.isPending || verM.isPending} onClick={save}>Save dataset version</Button>}
        </div>
      </CardBody></Card>
    </>
  )
}
