import { UploadCloud } from 'lucide-react'
import { useRef, useState } from 'react'
import { cn } from '@/lib/cn'
export function FileDrop({ accept, onFile, maxBytes, hint }: { accept: string; onFile: (f: File) => void; maxBytes: number; hint?: string }) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const [err, setErr] = useState<string>()
  const take = (f?: File) => {
    if (!f) return
    if (f.size > maxBytes) return setErr(`File is ${(f.size / 1048576).toFixed(1)} MB; limit is ${(maxBytes / 1048576).toFixed(0)} MB.`)
    if (!accept.split(',').some((a) => f.name.toLowerCase().endsWith(a.trim()))) return setErr(`Unsupported file type. Accepted: ${accept}`)
    setErr(undefined); onFile(f)
  }
  return (
    <div>
      <div role="button" tabIndex={0} onClick={() => input.current?.click()} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && input.current?.click()}
        onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files[0]) }}
        className={cn('flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed px-6 py-10 text-center transition-colors', over ? 'border-primary bg-primary/5' : 'hover:bg-elevated')}>
        <UploadCloud className="h-6 w-6 text-muted" aria-hidden /><div className="text-sm font-medium">Drag and drop a file, or click to browse</div>
        <div className="text-xs text-muted">{hint ?? `Accepted: ${accept}`}</div>
        <input ref={input} type="file" accept={accept} className="sr-only" aria-label="Select file" onChange={(e) => take(e.target.files?.[0])} />
      </div>
      {err && <p role="alert" className="mt-2 text-xs text-danger">{err}</p>}
    </div>
  )
}
