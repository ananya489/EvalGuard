import { KeyRound } from 'lucide-react'
import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardBody, CardHeader } from '@/components/ui/card'
import { Field, Input } from '@/components/ui/form'
import { getApiKey, request, setApiKey } from '@/services/api/client'
import { toast } from '@/stores/toast'

interface Me { name: string; role: string; project_id: string | null }

/** Real mode: enter the API key the dashboard sends with every request. */
export function ApiKeyCard() {
  const qc = useQueryClient()
  const [value, setValue] = useState('')
  const [stored, setStored] = useState(getApiKey())
  const [me, setMe] = useState<Me>()

  const test = async () => {
    try {
      const who = await request<Me>('/auth/me')
      setMe(who)
      toast.success(`Key accepted: ${who.name} (${who.role})`)
    } catch (e) {
      setMe(undefined)
      toast.error(e instanceof Error ? e.message : 'Key check failed')
    }
  }
  const save = async () => {
    setApiKey(value.trim())
    setStored(getApiKey())
    setValue('')
    await test()
    void qc.invalidateQueries()
  }
  const clear = () => { setApiKey(''); setStored(''); setMe(undefined); void qc.invalidateQueries() }

  return (
    <Card>
      <CardHeader title="API key" description="Sent as a Bearer token with every request. Stored in this browser only." />
      <CardBody className="space-y-3">
        <p className="flex items-center gap-2 text-sm">
          <KeyRound className="h-4 w-4" aria-hidden />
          {stored ? <span>Saved key <code className="font-mono">{stored.slice(0, 11)}…</code></span> : <span className="text-muted">No key saved. Create one with <code className="font-mono">python -m app.security create-key</code>.</span>}
          {me && <Badge tone="success">{me.role}{me.project_id ? ` · project ${me.project_id.slice(0, 8)}` : ' · all projects'}</Badge>}
        </p>
        <Field label="New API key" htmlFor="s-key"><Input id="s-key" type="password" autoComplete="off" placeholder="eg_…" value={value} onChange={(e) => setValue(e.target.value)} /></Field>
        <div className="flex gap-2">
          <Button variant="primary" disabled={!value.trim()} onClick={() => void save()}>Save key</Button>
          <Button variant="outline" disabled={!stored} onClick={() => void test()}>Test key</Button>
          <Button variant="outline" disabled={!stored} onClick={clear}>Remove key</Button>
        </div>
      </CardBody>
    </Card>
  )
}
