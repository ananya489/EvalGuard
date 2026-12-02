import { useEffect, useRef } from 'react'
import type { LogLine } from '@/types'
import { cn } from '@/lib/cn'
import { fmtTime } from '@/utils/format'
export const JsonViewer = ({ data }: { data: unknown }) => (
  <pre className="max-h-80 overflow-auto rounded-md border bg-bg p-3 font-mono text-xs leading-relaxed">{JSON.stringify(data, null, 2)}</pre>
)
const LC = { INFO: 'text-muted', WARN: 'text-warning', ERROR: 'text-danger' }
export function LogViewer({ lines, follow = false, height = 'h-72' }: { lines: LogLine[]; follow?: boolean; height?: string }) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => { if (follow) end.current?.scrollIntoView({ block: 'nearest' }) }, [lines.length, follow])
  return (
    <div role="log" aria-live="off" className={cn('overflow-auto rounded-md border bg-bg p-3 font-mono text-xs', height)}>
      {lines.length === 0 && <div className="text-muted">No log lines.</div>}
      {lines.map((l, i) => (<div key={i} className="whitespace-pre-wrap"><span className="text-muted">{fmtTime(l.ts)}</span> <span className={cn('font-semibold', LC[l.level])}>[{l.level}]</span> {l.message}</div>))}
      <div ref={end} />
    </div>
  )
}
