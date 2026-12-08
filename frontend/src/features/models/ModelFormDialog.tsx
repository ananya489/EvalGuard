import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { providerLabel } from '@/components/common/badges'
import { Button } from '@/components/ui/button'
import { Modal } from '@/components/ui/dialog'
import { Field, Input, Select, Textarea } from '@/components/ui/form'
import { modelSchema, PROVIDER_DEFAULTS, realModelSchema, type ModelForm } from '@/schemas/model'
import { REAL_MODE } from '@/components/common/ModeNotice'
import type { ModelConfig, Provider } from '@/types'
// Real mode: only providers the backend supports; endpoints and keys live on the server.
const PROVIDERS = (Object.keys(PROVIDER_DEFAULTS) as Provider[]).filter((p) => !REAL_MODE || ['gemini', 'groq', 'ollama'].includes(p))
const SCHEMA = REAL_MODE ? realModelSchema : modelSchema
const EMPTY: ModelForm = { displayName: '', provider: 'gemini', ...PROVIDER_DEFAULTS.gemini, credentialRef: 'secret://my-key', temperature: 0.2, maxOutputTokens: 1024, timeoutSec: 30, systemPrompt: '' }
export function ModelFormDialog({ open, onOpenChange, model, onSubmit }: { open: boolean; onOpenChange: (o: boolean) => void; model?: Partial<ModelConfig>; onSubmit: (v: ModelForm) => void }) {
  const f = useForm<ModelForm>({ resolver: zodResolver(SCHEMA) as never, defaultValues: EMPTY })
  useEffect(() => { if (open) f.reset(model ? { ...EMPTY, ...model, systemPrompt: model.systemPrompt ?? '' } as ModelForm : EMPTY) }, [open, model, f])
  const e = f.formState.errors
  const onProvider = (p: Provider) => { const d = PROVIDER_DEFAULTS[p]; f.setValue('baseUrl', d.baseUrl); f.setValue('execution', d.execution); f.setValue('modelId', d.modelId); f.setValue('credentialRef', d.execution === 'local' ? 'none' : 'secret://my-key') }
  return (
    <Modal wide open={open} onOpenChange={onOpenChange} title={model?.id ? 'Edit model configuration' : 'Add model'} description={REAL_MODE ? 'Provider API keys are not entered here. The backend reads them from backend/.env (GEMINI_API_KEY, GROQ_API_KEY); Ollama needs no key.' : 'Credentials are references only. Never paste real API keys; this frontend stores no secrets.'}
      footer={<><Button onClick={() => onOpenChange(false)}>Cancel</Button><Button variant="primary" onClick={f.handleSubmit((v) => { onSubmit(v); onOpenChange(false) })}>Save configuration</Button></>}>
      <form className="grid gap-4 sm:grid-cols-2" onSubmit={(ev) => ev.preventDefault()}>
        <Field label="Display name" htmlFor="m-name" error={e.displayName?.message}><Input id="m-name" {...f.register('displayName')} /></Field>
        <Field label="Provider" htmlFor="m-prov"><Select id="m-prov" {...f.register('provider', { onChange: (ev) => onProvider(ev.target.value as Provider) })}>{PROVIDERS.map((p) => <option key={p} value={p}>{providerLabel(p)}</option>)}</Select></Field>
        <Field label="Model identifier" htmlFor="m-id" error={e.modelId?.message}><Input id="m-id" className="font-mono" {...f.register('modelId')} /></Field>
        {!REAL_MODE && <>
        <Field label="Execution" htmlFor="m-exec"><Select id="m-exec" {...f.register('execution')}><option value="cloud">Cloud</option><option value="local">Local</option></Select></Field>
        <Field label="Base URL" htmlFor="m-url" error={e.baseUrl?.message}><Input id="m-url" className="font-mono" {...f.register('baseUrl')} /></Field>
        <Field label="Credential reference" htmlFor="m-cred" error={e.credentialRef?.message} hint="Placeholder only, e.g. secret://gemini-prod"><Input id="m-cred" className="font-mono" autoComplete="off" {...f.register('credentialRef')} /></Field>
        </>}
        {REAL_MODE && <p role="note" className="rounded-md border p-3 text-xs text-muted sm:col-span-2">Where keys go: provider keys in <code className="font-mono">backend/.env</code> (restart the API after editing); your EvalGuard API key in <b>Settings → API key</b>.</p>}
        <Field label="Temperature" htmlFor="m-temp" error={e.temperature?.message}><Input id="m-temp" type="number" step="0.1" {...f.register('temperature', { valueAsNumber: true })} /></Field>
        <Field label="Max output tokens" htmlFor="m-tok" error={e.maxOutputTokens?.message}><Input id="m-tok" type="number" {...f.register('maxOutputTokens', { valueAsNumber: true })} /></Field>
        <Field label="Timeout (seconds)" htmlFor="m-to" error={e.timeoutSec?.message}><Input id="m-to" type="number" {...f.register('timeoutSec', { valueAsNumber: true })} /></Field>
        <div className="sm:col-span-2"><Field label="System prompt (optional)" htmlFor="m-sys" error={e.systemPrompt?.message}><Textarea id="m-sys" {...f.register('systemPrompt')} /></Field></div>
      </form>
    </Modal>
  )
}
