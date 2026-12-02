import { seedDb, type DB } from '@/mocks/seed'
const KEY = 'evalguard.mock.db.v1'
let db: DB | null = null
/** Mock entities persist locally. Credentials are never stored: models only hold a reference string. */
export function getDb(): DB {
  if (db) return db
  try { const raw = localStorage.getItem(KEY); db = raw ? (JSON.parse(raw) as DB) : seedDb() } catch { db = seedDb() }
  return db
}
export function saveDb(): void {
  try { localStorage.setItem(KEY, JSON.stringify(db)) } catch { /* quota exceeded: keep in-memory state */ }
}
export function resetDb(): void { db = seedDb(); saveDb() }
export const delay = <T,>(v: T, ms = 120): Promise<T> => new Promise((res) => setTimeout(() => res(v), ms))
