import { z } from 'zod'
const looksLikeKey = (v: string) => /^(sk-|AIza|gsk_|xai-|Bearer\s)/i.test(v.trim()) || (v.length > 40 && !v.includes('://'))
export const modelSchema = z.object({
  displayName: z.string().trim().min(2, 'Display name is required').max(60),
  provider: z.enum(['gemini', 'groq', 'ollama', 'openai-compatible', 'custom-http']),
  modelId: z.string().trim().min(1, 'Model identifier is required').max(120),
  baseUrl: z.string().trim().url('Enter a valid URL (include http:// or https://)'),
  execution: z.enum(['cloud', 'local']),
  credentialRef: z.string().trim().max(120).refine((v) => !looksLikeKey(v), 'This looks like a real API key. Provider keys belong in backend/.env (GEMINI_API_KEY, GROQ_API_KEY), never in the browser. Enter a reference such as secret://my-key.'),
  temperature: z.number({ error: 'Enter a number' }).min(0, 'Min 0').max(2, 'Max 2'),
  maxOutputTokens: z.number({ error: 'Enter a number' }).int('Whole number').min(1).max(32768),
  timeoutSec: z.number({ error: 'Enter a number' }).int('Whole number').min(1).max(600),
  systemPrompt: z.string().max(4000).optional(),
})
export type ModelForm = z.infer<typeof modelSchema>

/** Real mode: the backend owns endpoints and credentials, so the form does not ask for them. */
export const realModelSchema = modelSchema.extend({
  provider: z.enum(['gemini', 'groq', 'ollama']),
  baseUrl: z.string(),
  credentialRef: z.string(),
})
export const PROVIDER_DEFAULTS: Record<ModelForm['provider'], { baseUrl: string; execution: 'cloud' | 'local'; modelId: string }> = {
  gemini: { baseUrl: 'https://generativelanguage.googleapis.com', execution: 'cloud', modelId: 'gemini-2.0-flash' },
  groq: { baseUrl: 'https://api.groq.com/openai/v1', execution: 'cloud', modelId: 'llama-3.3-70b-versatile' },
  ollama: { baseUrl: 'http://localhost:11434', execution: 'local', modelId: 'qwen2.5:7b' },
  'openai-compatible': { baseUrl: 'https://api.example.com/v1', execution: 'cloud', modelId: 'deepseek-chat' },
  'custom-http': { baseUrl: 'https://my-app.example.com/api/answer', execution: 'cloud', modelId: 'my-app-v1' },
}
