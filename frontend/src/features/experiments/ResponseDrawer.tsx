import { CheckCircle2, XCircle } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Modal } from '@/components/ui/dialog'
import { METRIC_LABELS } from '@/lib/stats'
import type { EvaluationResult, ModelConfig, TestCase } from '@/types'
import { fmtMs, fmtNum, pct } from '@/utils/format'
import { shortName } from '../overview/derive'

const Block = ({ label, children }: { label: string; children: React.ReactNode }) => (<div><div className="mb-1 text-xs font-medium text-muted">{label}</div><div className="whitespace-pre-wrap text-sm">{children}</div></div>)
export function ResponseDrawer({ open, onClose, result, testCase, siblings, models }: { open: boolean; onClose: () => void; result?: EvaluationResult; testCase?: TestCase; siblings: EvaluationResult[]; models: ModelConfig[] }) {
  const name = (id: string) => shortName(models.find((m) => m.id === id)?.displayName ?? id)
  return (
    <Modal side open={open} onOpenChange={(o) => !o && onClose()} title={`Response inspection${testCase ? ` · ${testCase.id}` : ''}`} description="Simulated response produced by the mock evaluator">
      {result && testCase && (<div className="space-y-5">
        <div className="flex flex-wrap items-center gap-2"><Badge tone={result.passed ? 'success' : 'danger'}>{result.passed ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}{result.passed ? 'Passed' : result.error ? 'Error' : 'Failed'}</Badge><Badge tone="primary">{name(result.modelId)}</Badge><Badge tone="warning">Simulated</Badge><Badge>{fmtMs(result.latencyMs)}</Badge><Badge>{fmtNum(result.tokens)} tokens</Badge></div>
        <Block label="Question">{testCase.input}</Block>
        <Block label="Expected answer">{testCase.expected_output}</Block>
        <Block label="Generated answer">{result.error ? <span className="text-danger">No answer generated.</span> : result.generatedAnswer}</Block>
        {testCase.context && <Block label="Source context"><span className="block rounded-md bg-elevated p-2 text-xs">{testCase.context}</span></Block>}
        {result.error && <Block label="Error details"><code className="rounded bg-danger/10 px-1.5 py-0.5 font-mono text-xs text-danger">{result.error}</code></Block>}
        {result.scores.length > 0 && <div><div className="mb-1 text-xs font-medium text-muted">Metric scores</div><div className="grid grid-cols-2 gap-2">{result.scores.map((s) => (<div key={s.metric} className="flex items-center justify-between rounded-md border px-2.5 py-1.5 text-xs"><span>{METRIC_LABELS[s.metric] ?? s.metric}</span><span className={s.passed ? 'text-success' : 'text-danger'}>{pct(s.value)}</span></div>))}</div></div>}
        {result.judgeExplanation && <Block label="Judge explanation">{result.judgeExplanation}</Block>}
        {siblings.length > 1 && <div><div className="mb-2 text-xs font-medium text-muted">Side-by-side: same question across models</div>
          <div className="grid gap-2 sm:grid-cols-2">{siblings.map((s) => (<div key={s.jobId} className={`rounded-md border p-2.5 text-xs ${s.jobId === result.jobId ? 'border-primary' : ''}`}><div className="mb-1 flex items-center justify-between font-medium"><span>{name(s.modelId)}</span><span className={s.passed ? 'text-success' : 'text-danger'}>{s.passed ? 'pass' : 'fail'} · {pct(s.scores.find((x) => x.metric === 'correctness')?.value)}</span></div><p className="text-muted">{s.error ? s.error : s.generatedAnswer}</p></div>))}</div></div>}
      </div>)}
    </Modal>
  )
}
