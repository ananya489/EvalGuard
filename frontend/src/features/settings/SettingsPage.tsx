import { useQueryClient } from '@tanstack/react-query'
import { Moon, Sun } from 'lucide-react'
import { useState } from 'react'
import { ConfirmDialog } from '@/components/common/ConfirmDialog'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Checkbox, Field, Input, Select } from '@/components/ui/form'
import { providerLabel } from '@/components/common/badges'
import { REAL_MODE } from '@/components/common/ModeNotice'
import { ApiKeyCard } from './ApiKeyCard'
import { resetDb } from '@/services/mock/db'
import { useSettings } from '@/stores/settings'
import { toast } from '@/stores/toast'
import { useUi } from '@/stores/ui'
import type { Provider } from '@/types'

export default function SettingsPage() {
  const s = useSettings(), { theme, setTheme } = useUi(), qc = useQueryClient()
  const [reset, setReset] = useState(false)
  const num = (k: 'concurrency' | 'maxRetries' | 'timeoutSec') => (e: React.ChangeEvent<HTMLInputElement>) => s.update({ [k]: Number(e.target.value) })
  const check = (k: 'notifyFailures' | 'notifyRegressions' | 'notifyCompletion', label: string) => <label className="flex items-center gap-2 text-sm"><Checkbox checked={s[k]} onChange={(e) => s.update({ [k]: e.target.checked })} />{label}</label>
  return (
    <>
      <PageHeader title="Settings" description={REAL_MODE ? 'Preferences and the API key are stored in this browser. Model provider credentials are configured on the server (GEMINI_API_KEY, GROQ_API_KEY, OLLAMA_BASE_URL).' : 'Preferences are stored locally in this browser. Authentication and provider credentials are placeholders in mock mode.'} />
      <div className="grid gap-4 lg:grid-cols-2">
        {REAL_MODE ? <ApiKeyCard /> : (
          <Card><CardHeader title="Connect to the backend" description="This dashboard is running on mock sample data, so it is not talking to your API." /><CardBody className="space-y-2 text-sm">
            <p>Stop this dev server and start it in real mode from <code className="font-mono">frontend/</code>:</p>
            <pre className="rounded-md border bg-bg p-2 font-mono text-xs">npm run dev:real</pre>
            <p className="text-muted">Then come back here to enter your EvalGuard API key (create one with <code className="font-mono">python -m app.security create-key</code>). Provider keys such as GEMINI_API_KEY go in <code className="font-mono">backend/.env</code>, not in the browser.</p>
          </CardBody></Card>
        )}
        <Card><CardHeader title="User profile" /><CardBody className="space-y-3"><Field label="Name" htmlFor="s-name"><Input id="s-name" value={s.name} onChange={(e) => s.update({ name: e.target.value })} /></Field><Field label="Email" htmlFor="s-mail"><Input id="s-mail" type="email" value={s.email} onChange={(e) => s.update({ email: e.target.value })} /></Field></CardBody></Card>
        <Card><CardHeader title="Workspace" /><CardBody className="space-y-3"><Field label="Workspace name" htmlFor="s-ws"><Input id="s-ws" value={s.workspace} onChange={(e) => s.update({ workspace: e.target.value })} /></Field>
          <div className="flex items-center justify-between rounded-md border p-3 text-sm"><span>Reset mock data to defaults</span><Button variant="danger" size="sm" onClick={() => setReset(true)}>Reset</Button></div></CardBody></Card>
        <Card><CardHeader title="Appearance" /><CardBody className="flex gap-2">{(['dark', 'light'] as const).map((t) => <Button key={t} variant={theme === t ? 'primary' : 'outline'} aria-pressed={theme === t} onClick={() => setTheme(t)}>{t === 'dark' ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}{t[0].toUpperCase() + t.slice(1)}</Button>)}</CardBody></Card>
        <Card><CardHeader title="Default evaluation configuration" /><CardBody className="grid gap-3 sm:grid-cols-3"><Field label="Concurrency" htmlFor="s-c"><Input id="s-c" type="number" value={s.concurrency} onChange={num('concurrency')} /></Field><Field label="Max retries" htmlFor="s-r"><Input id="s-r" type="number" value={s.maxRetries} onChange={num('maxRetries')} /></Field><Field label="Timeout (s)" htmlFor="s-t"><Input id="s-t" type="number" value={s.timeoutSec} onChange={num('timeoutSec')} /></Field></CardBody></Card>
        <Card><CardHeader title="Provider configuration" description={REAL_MODE ? 'Provider credentials live in the backend environment, never in the browser.' : 'Placeholders in mock mode.'} /><CardBody className="space-y-2">{(['gemini', 'groq', 'ollama', 'openai-compatible', 'custom-http'] as Provider[]).map((p) => (<div key={p} className="flex items-center justify-between gap-3 text-sm"><span>{providerLabel(p)}</span><span className="flex items-center gap-2"><Input aria-label={`${providerLabel(p)} credential`} disabled value="Not configured" className="h-8 w-40" readOnly /><Badge tone="warning">Backend required</Badge></span></div>))}</CardBody></Card>
        <Card><CardHeader title="Notifications & data export" /><CardBody className="space-y-3">{check('notifyFailures', 'Notify on failed experiments')}{check('notifyRegressions', 'Notify on detected regressions')}{check('notifyCompletion', 'Notify on completion')}
          <Field label="Preferred export format" htmlFor="s-exp"><Select id="s-exp" value={s.exportFormat} onChange={(e) => s.update({ exportFormat: e.target.value as 'csv' | 'json' })}><option value="csv">CSV</option><option value="json">JSON</option></Select></Field></CardBody></Card>
      </div>
      <ConfirmDialog open={reset} onOpenChange={setReset} title="Reset mock data" confirmLabel="Reset" description="This replaces all locally persisted projects, datasets, models and experiments with the seed data." onConfirm={() => { resetDb(); void qc.invalidateQueries(); toast.success('Mock data reset') }} />
    </>
  )
}
