import { computeDelta, diffCases } from "@/lib/regression"
import { evaluateGate } from "@/lib/gates"
import { validateRecords } from "@/lib/datasetValidation"
import type { QualityGate } from "@/types"

describe("regression", () => {
  it("separates percentage points from relative percent (spec example 94% -> 82%)", () => {
    const d = computeDelta("correctness", 0.94, 0.82)
    expect(d.deltaPoints).toBe(-12)
    expect(d.deltaRelativePct).toBe(-12.77)
    expect(d.severity).toBe("critical")
  })
  it("flags newly failed and improved cases", () => {
    expect(diffCases({ a: true, b: false, c: true }, { a: false, b: true, c: true })).toEqual({ newlyFailed: ["a"], improved: ["b"] })
  })
})
describe("quality gates", () => {
  const gate: QualityGate = { id: "g", projectId: "p", name: "drop", metric: "correctness_drop_max", threshold: 5, enabled: true }
  it("fails when drop exceeds 5pp", () => {
    expect(evaluateGate(gate, { correctness: 0.82, baselineCorrectness: 0.94, passRate: 1, avgLatencyMs: 1, errorRate: 0, costUsd: 0 }).passed).toBe(false)
  })
  it("passes when drop is within threshold", () => {
    expect(evaluateGate(gate, { correctness: 0.91, baselineCorrectness: 0.94, passRate: 1, avgLatencyMs: 1, errorRate: 0, costUsd: 0 }).passed).toBe(true)
  })
  it("fails explicitly with no baseline", () => {
    expect(evaluateGate(gate, { correctness: 0.9, passRate: 1, avgLatencyMs: 1, errorRate: 0, costUsd: 0 }).reason).toMatch(/baseline/)
  })
})
describe("dataset validation", () => {
  it("reports invalid and duplicate rows without discarding silently", () => {
    const r = validateRecords([
      { id: "1", input: "q1", expected_output: "a1" },
      { id: "1", input: "q2", expected_output: "a2" },
      { id: "3", input: "", expected_output: "a3" },
      { id: "4", input: "q1", expected_output: "a1" },
    ])
    expect(r.total).toBe(4); expect(r.valid).toHaveLength(1)
    expect(r.missingRequired).toBe(1); expect(r.duplicates).toBe(2)
    expect(r.invalidRows).toEqual([2, 3, 4])
  })
})
