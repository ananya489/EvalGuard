// 127.0.0.1 rather than localhost: uvicorn listens on IPv4 only, and "localhost"
// can resolve to the IPv6 address ::1 first.
export const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000/api/v1'
export const USE_MOCK_API: boolean = import.meta.env.VITE_USE_MOCK_API !== 'false'

const KEY_STORAGE = 'evalguard.apiKey'

/** API key for real mode, kept in this browser's localStorage only. */
export function getApiKey(): string {
  try { return localStorage.getItem(KEY_STORAGE) ?? '' } catch { return '' }
}
export function setApiKey(key: string): void {
  try { if (key) localStorage.setItem(KEY_STORAGE, key); else localStorage.removeItem(KEY_STORAGE) } catch { /* storage unavailable */ }
}
const authHeaders = (): Record<string, string> => { const k = getApiKey(); return k ? { Authorization: `Bearer ${k}` } : {} }

export class ApiError extends Error {
  status: number
  code?: string
  constructor(status: number, message: string, code?: string) { super(message); this.status = status; this.code = code }
}

/**
 * Turn a backend error body into a readable message. Handles the app's
 * `{error: {code, message, details}}` envelope and FastAPI's `{detail}`.
 */
export function parseErrorBody(status: number, text: string, fallback: string): ApiError {
  try {
    const body = JSON.parse(text) as { error?: { code?: string; message?: string; details?: { field?: string; message?: string }[] }; detail?: unknown }
    if (body.error?.message) {
      const first = body.error.details?.[0]
      const field = first?.field ? first.field.replace(/^body\./, '') : undefined
      const message = first?.message ? `${body.error.message}: ${field ? `${field} – ` : ''}${first.message}` : body.error.message
      return new ApiError(status, message, body.error.code)
    }
    if (typeof body.detail === 'string') return new ApiError(status, body.detail)
  } catch { /* not JSON */ }
  return new ApiError(status, text || fallback)
}

async function send<T>(path: string, init: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_BASE_URL}${path}`, init)
  } catch {
    throw new ApiError(0, `Cannot reach the EvalGuard API at ${API_BASE_URL}. Is the backend running?`)
  }
  if (!res.ok) {
    const error = parseErrorBody(res.status, await res.text(), res.statusText)
    if (res.status === 401) error.message = `${error.message}. Add a valid API key in Settings.`
    throw error
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T)
}

export function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  return send<T>(path, { ...init, headers: { 'Content-Type': 'application/json', ...authHeaders(), ...init.headers } })
}

/** Multipart upload; the browser sets the Content-Type boundary itself. */
export function upload<T>(path: string, form: FormData): Promise<T> {
  return send<T>(path, { method: 'POST', body: form, headers: authHeaders() })
}

export const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) })
