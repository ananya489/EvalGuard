// Form schemas keep their messages after the zod 4 upgrade.
import { describe, expect, it } from 'vitest'
import { gateSchema } from '@/schemas/gate'
import { modelSchema } from '@/schemas/model'
import { projectSchema } from '@/schemas/project'
import { detailsSchema, settingsSchema } from '@/schemas/experiment'

const firstMessage = (r: { success: boolean; error?: { issues: { message: string }[] } }) => r.error?.issues[0]?.message

const model = { displayName: 'Local Qwen', provider: 'ollama' as const, modelId: 'qwen2.5:7b', baseUrl: 'http://localhost:11434', execution: 'local' as const, credentialRef: '', temperature: 0.3, maxOutputTokens: 512, timeoutSec: 60 }

describe('form schemas (zod 4)', () => {
  it('accepts a valid model and rejects non-numbers with the custom message', () => {
    expect(modelSchema.safeParse(model).success).toBe(true)
    expect(firstMessage(modelSchema.safeParse({ ...model, temperature: Number.NaN }))).toBe('Enter a number')
    expect(firstMessage(modelSchema.safeParse({ ...model, maxOutputTokens: 1.5 }))).toBe('Whole number')
    expect(firstMessage(modelSchema.safeParse({ ...model, temperature: 3 }))).toBe('Max 2')
  })
  it('keeps URL and raw-key checks on models', () => {
    expect(firstMessage(modelSchema.safeParse({ ...model, baseUrl: 'localhost' }))).toBe('Enter a valid URL (include http:// or https://)')
    // Pasting a real provider key explains where keys belong instead.
    expect(firstMessage(modelSchema.safeParse({ ...model, credentialRef: 'AIzaSyExampleExampleExample' }))).toContain('backend/.env')
    expect(firstMessage(modelSchema.safeParse({ ...model, credentialRef: 'gsk_example' }))).toContain('backend/.env')
  })
  it('validates projects, experiment details and settings', () => {
    expect(firstMessage(projectSchema.safeParse({ name: 'x', description: '', status: 'active' }))).toBe('Name must be at least 2 characters')
    expect(firstMessage(detailsSchema.safeParse({ name: 'ab', projectId: 'p' }))).toBe('Name must be at least 3 characters')
    expect(firstMessage(settingsSchema.safeParse({ concurrency: 64, maxRetries: 1, timeoutSec: 10 }))).toBe('Max 32')
  })
  it('validates quality gate numbers', () => {
    const gate = { name: 'Floor', projectId: 'p', metric: 'correctness_min', threshold: 80, enabled: true }
    expect(gateSchema.safeParse(gate).success).toBe(true)
    expect(gateSchema.safeParse({ ...gate, threshold: Number.NaN }).success).toBe(false)
  })
})
