// T008 matrix model unit tests: counts, filters and sorting, all against
// the real backend matrix JSON (read-only imports).
import { describe, expect, it } from 'vitest'
import matrixJson from '../../public/data/COMPATIBILITY_MATRIX.json'
import type { MatrixCase } from '../../src/data/backend'
import {
  ALL_CLASSES,
  DEFAULT_FILTERS,
  buildMatrixRows,
  countByClass,
  filterMatrixRows,
  perMutationCounts,
  sortMatrixRows,
  visibleCellCount,
} from '../../src/compatibility-matrix/matrixModel'

const cases = matrixJson.cases as MatrixCase[]
const mutationCases = cases.filter((c) => c.mutation_class !== 'CONTROL')
const controlCases = cases.filter((c) => c.mutation_class === 'CONTROL')

describe('matrix model', () => {
  it('builds 24 rows x 6 mutation classes from the 144 mutation cases', () => {
    const rows = buildMatrixRows(cases)
    expect(rows).toHaveLength(24)
    for (const row of rows) expect(Object.keys(row.cells)).toHaveLength(6)
    expect(visibleCellCount(rows)).toBe(144)
  })

  it('counts COMPATIBLE 72 / MIGRATION_REQUIRED 48 / INCOMPATIBLE 48 / UNVERIFIABLE 0', () => {
    expect(countByClass(cases)).toEqual({
      COMPATIBLE: 72,
      MIGRATION_REQUIRED: 48,
      INCOMPATIBLE: 48,
      UNVERIFIABLE: 0,
    })
  })

  it('each mutation class is 8 / 8 / 8 across its 24 cases', () => {
    const per = perMutationCounts(cases)
    for (const m of Object.keys(per)) {
      expect(per[m as keyof typeof per]).toEqual({
        COMPATIBLE: 8,
        MIGRATION_REQUIRED: 8,
        INCOMPATIBLE: 8,
        UNVERIFIABLE: 0,
      })
    }
  })

  it('24 control cases exist and are all COMPATIBLE', () => {
    expect(controlCases).toHaveLength(24)
    expect(controlCases.every((c) => c.actual_class === 'COMPATIBLE')).toBe(true)
  })

  it('class filter hides only that class', () => {
    const rows = buildMatrixRows(cases)
    const filtered = filterMatrixRows(rows, {
      ...DEFAULT_FILTERS,
      classes: new Set(['INCOMPATIBLE']),
    })
    // 8 INCOMPATIBLE per mutation class x 6 classes = 48 cells, 2 per row.
    expect(filtered).toHaveLength(24)
    expect(visibleCellCount(filtered)).toBe(48)
    for (const row of filtered) {
      for (const c of Object.values(row.cells)) expect(c!.actual_class).toBe('INCOMPATIBLE')
    }
  })

  it('mutation-class filter keeps only that column', () => {
    const rows = buildMatrixRows(cases)
    const filtered = filterMatrixRows(rows, {
      ...DEFAULT_FILTERS,
      mutationClass: 'M03_STATE_KEY_RENAME',
    })
    expect(visibleCellCount(filtered)).toBe(24)
    for (const row of filtered) {
      expect(Object.keys(row.cells)).toEqual(['M03_STATE_KEY_RENAME'])
    }
  })

  it('checkpoint query filters rows by substring', () => {
    const rows = buildMatrixRows(cases)
    const filtered = filterMatrixRows(rows, { ...DEFAULT_FILTERS, checkpointQuery: 'CP-G02' })
    expect(filtered).toHaveLength(6)
    expect(filtered.every((r) => r.checkpoint_id.includes('CP-G02'))).toBe(true)
  })

  it('only-mismatches filter shows nothing: backend reports 0 mismatches', () => {
    const rows = buildMatrixRows(cases)
    const filtered = filterMatrixRows(rows, { ...DEFAULT_FILTERS, onlyMismatches: true })
    expect(filtered).toHaveLength(0)
    expect(cases.filter((c) => !c.match)).toHaveLength(0)
  })

  it('severity sort puts rows containing INCOMPATIBLE first', () => {
    const rows = buildMatrixRows(cases)
    const sorted = sortMatrixRows(rows, 'severity')
    // Every checkpoint row contains exactly one INCOMPATIBLE cell, so the
    // tie-break is checkpoint order.
    expect(sorted.map((r) => r.checkpoint_id)).toEqual(
      [...rows].map((r) => r.checkpoint_id).sort(),
    )
    const desc = sortMatrixRows(rows, 'checkpoint-desc')
    expect(desc[0].checkpoint_id).toBe('CP-G04-P06')
    expect(desc[desc.length - 1].checkpoint_id).toBe('CP-G01-P01')
  })

  it('ALL_CLASSES covers all four classification values', () => {
    expect([...ALL_CLASSES].sort()).toEqual([
      'COMPATIBLE',
      'INCOMPATIBLE',
      'MIGRATION_REQUIRED',
      'UNVERIFIABLE',
    ])
    expect(mutationCases).toHaveLength(144)
  })
})
