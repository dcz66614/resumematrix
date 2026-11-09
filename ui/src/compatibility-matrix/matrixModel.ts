// Pure matrix model for T008. No React, no fetching, no classification
// inference: every class, count and label here is derived from the backend
// matrix cases the caller passes in (verbatim `actual_class` values).

import type { CompatibilityClass, MatrixCase } from '../data/backend'

export const MUTATION_CLASSES = [
  'M01_NODE_RENAME',
  'M02_NODE_DELETE',
  'M03_STATE_KEY_RENAME',
  'M04_FIELD_TYPE_NARROWING',
  'M05_TOOL_NAME_CHANGE',
  'M06_PENDING_TOOL_PARAM_CHANGE',
] as const

export type MutationClass = (typeof MUTATION_CLASSES)[number]

export const MUTATION_CLASS_LABELS: Record<MutationClass, string> = {
  M01_NODE_RENAME: 'M01 node rename',
  M02_NODE_DELETE: 'M02 node delete',
  M03_STATE_KEY_RENAME: 'M03 state key rename',
  M04_FIELD_TYPE_NARROWING: 'M04 field type narrowing',
  M05_TOOL_NAME_CHANGE: 'M05 tool name change',
  M06_PENDING_TOOL_PARAM_CHANGE: 'M06 pending tool parameter change',
}

export const ALL_CLASSES: CompatibilityClass[] = [
  'COMPATIBLE',
  'MIGRATION_REQUIRED',
  'INCOMPATIBLE',
  'UNVERIFIABLE',
]

/** Short cell text. The full class name is always shown as well (title +
 *  aria-label), so colour is never the only signal. */
export const CLASS_SHORT: Record<CompatibilityClass, string> = {
  COMPATIBLE: 'C',
  MIGRATION_REQUIRED: 'MR',
  INCOMPATIBLE: 'I',
  UNVERIFIABLE: 'U',
}

/** Severity order for sorting: worst first. */
export const CLASS_SEVERITY: Record<CompatibilityClass, number> = {
  INCOMPATIBLE: 0,
  UNVERIFIABLE: 1,
  MIGRATION_REQUIRED: 2,
  COMPATIBLE: 3,
}

export interface MatrixRow {
  checkpoint_id: string
  /** One entry per mutation class; null when the backend has no case there. */
  cells: Partial<Record<MutationClass, MatrixCase>>
}

export function buildMatrixRows(matrixCases: MatrixCase[]): MatrixRow[] {
  const byCheckpoint = new Map<string, MatrixRow>()
  for (const c of matrixCases) {
    if (c.mutation_class === 'CONTROL') continue
    let row = byCheckpoint.get(c.checkpoint_id)
    if (!row) {
      row = { checkpoint_id: c.checkpoint_id, cells: {} }
      byCheckpoint.set(c.checkpoint_id, row)
    }
    row.cells[c.mutation_class as MutationClass] = c
  }
  return [...byCheckpoint.values()].sort((a, b) =>
    a.checkpoint_id.localeCompare(b.checkpoint_id),
  )
}

export function countByClass(cases: MatrixCase[]): Record<CompatibilityClass, number> {
  const counts: Record<CompatibilityClass, number> = {
    COMPATIBLE: 0,
    MIGRATION_REQUIRED: 0,
    INCOMPATIBLE: 0,
    UNVERIFIABLE: 0,
  }
  for (const c of cases) counts[c.actual_class] += 1
  return counts
}

export function perMutationCounts(
  cases: MatrixCase[],
): Record<MutationClass, Record<CompatibilityClass, number>> {
  const out = {} as Record<MutationClass, Record<CompatibilityClass, number>>
  for (const m of MUTATION_CLASSES) {
    out[m] = countByClass(cases.filter((c) => c.mutation_class === m))
  }
  return out
}

export interface MatrixFilters {
  /** Classes to show; a cell whose class is not in the set is hidden. */
  classes: Set<CompatibilityClass>
  /** Single mutation class to show, or 'ALL'. */
  mutationClass: MutationClass | 'ALL'
  /** Case-insensitive substring match on checkpoint id. */
  checkpointQuery: string
  /** When true, only cells whose backend match flag is false are shown. */
  onlyMismatches: boolean
}

export const DEFAULT_FILTERS: MatrixFilters = {
  classes: new Set(ALL_CLASSES),
  mutationClass: 'ALL',
  checkpointQuery: '',
  onlyMismatches: false,
}

function cellVisible(c: MatrixCase, f: MatrixFilters): boolean {
  if (!f.classes.has(c.actual_class)) return false
  if (f.mutationClass !== 'ALL' && c.mutation_class !== f.mutationClass) return false
  if (f.onlyMismatches && c.match) return false
  return true
}

/** Apply filters to rows. Cells that fail the filter become null; rows whose
 *  checkpoint id fails the query, or which end up with no visible cell, are
 *  dropped. The backend case objects are never mutated. */
export function filterMatrixRows(rows: MatrixRow[], f: MatrixFilters): MatrixRow[] {
  const q = f.checkpointQuery.trim().toLowerCase()
  const out: MatrixRow[] = []
  for (const row of rows) {
    if (q && !row.checkpoint_id.toLowerCase().includes(q)) continue
    const cells: MatrixRow['cells'] = {}
    let visible = 0
    for (const m of MUTATION_CLASSES) {
      const c = row.cells[m]
      if (c && cellVisible(c, f)) {
        cells[m] = c
        visible += 1
      }
    }
    if (visible > 0) out.push({ checkpoint_id: row.checkpoint_id, cells })
  }
  return out
}

export type MatrixSortKey = 'checkpoint-asc' | 'checkpoint-desc' | 'severity'

function rowWorstSeverity(row: MatrixRow): number {
  let worst = Infinity
  for (const c of Object.values(row.cells)) {
    if (c) worst = Math.min(worst, CLASS_SEVERITY[c.actual_class])
  }
  return worst
}

export function sortMatrixRows(rows: MatrixRow[], key: MatrixSortKey): MatrixRow[] {
  const copy = [...rows]
  switch (key) {
    case 'checkpoint-asc':
      return copy.sort((a, b) => a.checkpoint_id.localeCompare(b.checkpoint_id))
    case 'checkpoint-desc':
      return copy.sort((a, b) => b.checkpoint_id.localeCompare(a.checkpoint_id))
    case 'severity':
      return copy.sort(
        (a, b) =>
          rowWorstSeverity(a) - rowWorstSeverity(b) ||
          a.checkpoint_id.localeCompare(b.checkpoint_id),
      )
  }
}

/** Visible-cell count after filtering (used for the "N of 144 shown" line). */
export function visibleCellCount(rows: MatrixRow[]): number {
  let n = 0
  for (const row of rows) n += Object.keys(row.cells).length
  return n
}
