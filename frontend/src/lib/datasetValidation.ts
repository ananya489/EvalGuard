import type { TestCase } from "@/types"

export interface ValidationIssue { row: number; kind: "missing_required" | "duplicate_id" | "duplicate_record"; message: string }
export interface ValidationReport { total: number; valid: TestCase[]; invalidRows: number[]; issues: ValidationIssue[]; missingRequired: number; duplicates: number }

export const MAX_FILE_BYTES = 10 * 1024 * 1024
const REQUIRED = ["id", "input", "expected_output"] as const

export function validateRecords(rows: Record<string, unknown>[]): ValidationReport {
  const issues: ValidationIssue[] = [], valid: TestCase[] = [], invalid = new Set<number>()
  const ids = new Set<string>(), sigs = new Set<string>()
  rows.forEach((r, i) => {
    const row = i + 1
    const missing = REQUIRED.filter((f) => r[f] === undefined || r[f] === null || String(r[f]).trim() === "")
    if (missing.length) { invalid.add(row); issues.push({ row, kind: "missing_required", message: `Missing: ${missing.join(", ")}` }); return }
    const id = String(r.id).trim(), sig = `${r.input}\u0000${r.expected_output}`
    if (ids.has(id)) { invalid.add(row); issues.push({ row, kind: "duplicate_id", message: `Duplicate id "${id}"` }); return }
    if (sigs.has(sig)) { invalid.add(row); issues.push({ row, kind: "duplicate_record", message: "Duplicate input/expected_output pair" }); return }
    ids.add(id); sigs.add(sig)
    valid.push({ id, input: String(r.input), expected_output: String(r.expected_output),
      context: r.context ? String(r.context) : undefined, category: r.category ? String(r.category) : undefined,
      metadata: parseMeta(r.metadata) })
  })
  return { total: rows.length, valid, invalidRows: [...invalid], issues,
    missingRequired: issues.filter((x) => x.kind === "missing_required").length,
    duplicates: issues.filter((x) => x.kind !== "missing_required").length }
}
function parseMeta(v: unknown): Record<string, unknown> | undefined {
  if (!v) return undefined
  if (typeof v === "object") return v as Record<string, unknown>
  try { return JSON.parse(String(v)) as Record<string, unknown> } catch { return { raw: String(v) } }
}
