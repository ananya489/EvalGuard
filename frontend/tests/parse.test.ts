import { describe, expect, it } from 'vitest'
import { parseDatasetFile } from '@/features/datasets/parse'
import { validateRecords } from '@/lib/datasetValidation'

const file = (name: string, text: string) => new File([text], name)
describe('dataset file parsing', () => {
  it('parses CSV with headers and validates', async () => {
    const p = await parseDatasetFile(file('a.csv', 'id,input,expected_output,category\n1,q1,a1,x\n2,q2,,y\n'))
    expect(p.format).toBe('csv'); expect(p.rows).toHaveLength(2)
    const r = validateRecords(p.rows); expect(r.valid).toHaveLength(1); expect(r.missingRequired).toBe(1)
  })
  it('parses JSON arrays and wrapped objects', async () => {
    expect((await parseDatasetFile(file('a.json', '[{"id":"1","input":"q","expected_output":"a"}]'))).rows).toHaveLength(1)
    expect((await parseDatasetFile(file('b.json', '{"cases":[{"id":"1"}]}'))).rows).toHaveLength(1)
  })
  it('rejects malformed and empty files with clear errors', async () => {
    await expect(parseDatasetFile(file('x.json', '{oops'))).rejects.toThrow(/Invalid JSON/)
    await expect(parseDatasetFile(file('x.json', '[]'))).rejects.toThrow(/no records/)
    await expect(parseDatasetFile(file('x.json', '"str"'))).rejects.toThrow(/array/)
    await expect(parseDatasetFile(file('x.csv', 'id,input\n'))).rejects.toThrow(/no data rows/)
  })
})
