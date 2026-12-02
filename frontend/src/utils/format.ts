const D = (s: string | undefined, o: Intl.DateTimeFormatOptions) => (s ? new Date(s).toLocaleString('en-GB', o) : '—')
export const fmtDate = (s?: string) => D(s, { day: '2-digit', month: 'short', year: 'numeric' })
export const fmtDateTime = (s?: string) => D(s, { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false })
export const fmtTime = (s?: string) => D(s, { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
export const fmtDuration = (sec?: number) => {
  if (sec === undefined) return '—'
  const s = Math.round(sec), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60)
  return h ? `${h}h ${m}m` : m ? `${m}m ${s % 60}s` : `${s}s`
}
export const pct = (f?: number, d = 1) => (f === undefined || Number.isNaN(f) ? '—' : `${(f * 100).toFixed(d)}%`)
export const fmtNum = (n?: number) => (n === undefined ? '—' : n.toLocaleString('en-US'))
export const fmtMoney = (n?: number) => (n === undefined ? '—' : n === 0 ? '$0.00' : n < 1 ? `$${n.toFixed(4)}` : `$${n.toFixed(2)}`)
export const fmtMs = (ms?: number) => (ms === undefined ? '—' : ms >= 1000 ? `${(ms / 1000).toFixed(2)}s` : `${Math.round(ms)}ms`)
export const titleCase = (s: string) => s.replace(/[_-]/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
export const uid = (p: string) => `${p}_${Math.random().toString(36).slice(2, 9)}`
