import Papa from 'papaparse'
export interface ParsedFile { rows: Record<string, unknown>[]; columns: string[]; format: 'csv' | 'json' }
export const FIELDS = [{ key: 'id', required: true }, { key: 'input', required: true }, { key: 'expected_output', required: true }, { key: 'context', required: false }, { key: 'category', required: false }, { key: 'metadata', required: false }] as const
export async function parseDatasetFile(file: File): Promise<ParsedFile> {
  const text = await file.text()
  if (file.name.toLowerCase().endsWith('.csv')) {
    const r = Papa.parse<Record<string, unknown>>(text, { header: true, skipEmptyLines: true })
    if (r.errors.length && r.data.length === 0) throw new Error(`CSV parse error: ${r.errors[0].message}`)
    if (r.data.length === 0) throw new Error('The CSV file contains no data rows.')
    return { rows: r.data, columns: r.meta.fields ?? Object.keys(r.data[0]), format: 'csv' }
  }
  let data: unknown
  try { data = JSON.parse(text) } catch (e) { throw new Error(`Invalid JSON: ${(e as Error).message}`) }
  const arr = Array.isArray(data) ? data : data && typeof data === 'object' ? (['cases', 'test_cases', 'data', 'items'].map((k) => (data as Record<string, unknown>)[k]).find(Array.isArray) as unknown[] | undefined) : undefined
  if (!arr) throw new Error('JSON must be an array of objects, or an object with a "cases"/"data" array.')
  if (arr.length === 0) throw new Error('The JSON file contains no records.')
  if (!arr.every((x) => x && typeof x === 'object' && !Array.isArray(x))) throw new Error('Every JSON record must be an object.')
  const rows = arr as Record<string, unknown>[]
  return { rows, columns: [...new Set(rows.flatMap((r) => Object.keys(r)))], format: 'json' }
}
export const SAMPLE_ROWS = [
  { id: 'q-001', input: 'What is the time complexity of binary search?', expected_output: 'O(log n)', context: '', category: 'Algorithms', metadata: '{"difficulty":"easy"}' },
  { id: 'q-002', input: 'What does ACID stand for?', expected_output: 'Atomicity, Consistency, Isolation, Durability', context: '', category: 'Databases', metadata: '{"difficulty":"easy"}' },
]
