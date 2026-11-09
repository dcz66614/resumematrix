// Compatibility matrix view for T008: 24 checkpoints x 6 mutation classes,
// plus the 24 unmodified control cases. Every cell shows the backend
// classification as text (abbreviation + full name in the aria-label/title);
// colour is never the only signal. Clicking a cell opens CaseEvidence.
import { useMemo, useState } from 'react'
import type { BackendData, CompatibilityClass, MatrixCase } from '../data/backend'
import { CaseEvidence } from '../case-evidence/CaseEvidence'
import {
  ALL_CLASSES,
  CLASS_SHORT,
  MUTATION_CLASSES,
  MUTATION_CLASS_LABELS,
  buildMatrixRows,
  countByClass,
  filterMatrixRows,
  perMutationCounts,
  sortMatrixRows,
  visibleCellCount,
  type MatrixFilters,
  type MatrixSortKey,
} from './matrixModel'

interface CompatibilityMatrixProps {
  data: BackendData
  onOpenInGraph: (caseId: string) => void
}

export function CompatibilityMatrix({ data, onOpenInGraph }: CompatibilityMatrixProps) {
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null)
  const [visibleClasses, setVisibleClasses] = useState<Set<CompatibilityClass>>(
    new Set(ALL_CLASSES),
  )
  const [mutationFilter, setMutationFilter] = useState<string>('ALL')
  const [checkpointQuery, setCheckpointQuery] = useState('')
  const [onlyMismatches, setOnlyMismatches] = useState(false)
  const [sortKey, setSortKey] = useState<MatrixSortKey>('checkpoint-asc')

  const rows = useMemo(() => buildMatrixRows(data.matrixCases), [data.matrixCases])
  const counts = useMemo(() => countByClass(data.matrixCases), [data.matrixCases])
  const perMutation = useMemo(
    () => perMutationCounts(data.matrixCases),
    [data.matrixCases],
  )
  const mutationCases = useMemo(
    () => data.matrixCases.filter((c) => c.mutation_class !== 'CONTROL'),
    [data.matrixCases],
  )
  const controlCases = useMemo(
    () => data.matrixCases.filter((c) => c.mutation_class === 'CONTROL'),
    [data.matrixCases],
  )
  const filters: MatrixFilters = {
    classes: visibleClasses,
    mutationClass:
      mutationFilter === 'ALL'
        ? 'ALL'
        : (mutationFilter as (typeof MUTATION_CLASSES)[number]),
    checkpointQuery,
    onlyMismatches,
  }
  const visibleRows = useMemo(
    () => sortMatrixRows(filterMatrixRows(rows, filters), sortKey),
    [rows, filters, sortKey],
  )
  const shownCells = visibleCellCount(visibleRows)
  const mismatches = data.matrixCases.filter((c) => !c.match)

  const shownMutationClasses: (typeof MUTATION_CLASSES)[number][] =
    mutationFilter === 'ALL'
      ? [...MUTATION_CLASSES]
      : [mutationFilter as (typeof MUTATION_CLASSES)[number]]

  function toggleClass(cls: CompatibilityClass) {
    setVisibleClasses((prev) => {
      const next = new Set(prev)
      if (next.has(cls)) next.delete(cls)
      else next.add(cls)
      return next
    })
  }

  function cellButton(c: MatrixCase) {
    return (
      <button
        type="button"
        className={`matrix-cell matrix-cell-${c.actual_class.toLowerCase()}`}
        aria-label={`${c.checkpoint_id}, ${c.mutation_class}, ${c.actual_class}, open evidence for ${c.case_id}`}
        title={`${c.case_id} — ${c.actual_class}`}
        onClick={() => setSelectedCaseId(c.case_id)}
      >
        <span aria-hidden="true">{CLASS_SHORT[c.actual_class]}</span>
        <span className="sr-only">{c.actual_class}</span>
      </button>
    )
  }

  return (
    <div className="compatibility-matrix">
      <h2>Compatibility matrix — 24 checkpoints × 6 mutation classes</h2>
      <p data-testid="matrix-summary">
        {data.matrixCases.length} cases total (144 mutation cases + 24 controls) ·{' '}
        COMPATIBLE {counts.COMPATIBLE} · MIGRATION_REQUIRED {counts.MIGRATION_REQUIRED} ·{' '}
        INCOMPATIBLE {counts.INCOMPATIBLE} · UNVERIFIABLE {counts.UNVERIFIABLE} · backend
        match {data.matrixCases.length - mismatches.length}/{data.matrixCases.length}
      </p>

      <h3>Counts per mutation class (backend actual_class)</h3>
      <table aria-label="Counts per mutation class">
        <thead>
          <tr>
            <th scope="col">Mutation class</th>
            <th scope="col">COMPATIBLE</th>
            <th scope="col">MIGRATION_REQUIRED</th>
            <th scope="col">INCOMPATIBLE</th>
            <th scope="col">UNVERIFIABLE</th>
          </tr>
        </thead>
        <tbody>
          {MUTATION_CLASSES.map((m) => (
            <tr key={m}>
              <th scope="row">{MUTATION_CLASS_LABELS[m]}</th>
              <td>{perMutation[m].COMPATIBLE}</td>
              <td>{perMutation[m].MIGRATION_REQUIRED}</td>
              <td>{perMutation[m].INCOMPATIBLE}</td>
              <td>{perMutation[m].UNVERIFIABLE}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <fieldset>
        <legend>Filter and sort</legend>
        <div>
          {ALL_CLASSES.map((cls) => (
            <label key={cls}>
              <input
                type="checkbox"
                checked={visibleClasses.has(cls)}
                onChange={() => toggleClass(cls)}
              />{' '}
              {cls}
            </label>
          ))}
        </div>
        <label>
          Mutation class:{' '}
          <select
            value={mutationFilter}
            onChange={(e) => setMutationFilter(e.target.value)}
            aria-label="Filter by mutation class"
          >
            <option value="ALL">All (M01–M06)</option>
            {MUTATION_CLASSES.map((m) => (
              <option key={m} value={m}>
                {MUTATION_CLASS_LABELS[m]}
              </option>
            ))}
          </select>
        </label>{' '}
        <label>
          Checkpoint:{' '}
          <input
            type="search"
            value={checkpointQuery}
            onChange={(e) => setCheckpointQuery(e.target.value)}
            placeholder="e.g. CP-G02"
            aria-label="Filter by checkpoint"
          />
        </label>{' '}
        <label>
          <input
            type="checkbox"
            checked={onlyMismatches}
            onChange={(e) => setOnlyMismatches(e.target.checked)}
          />{' '}
          Only backend mismatches (expected ≠ actual)
        </label>{' '}
        <label>
          Sort rows:{' '}
          <select
            value={sortKey}
            onChange={(e) => setSortKey(e.target.value as MatrixSortKey)}
            aria-label="Sort matrix rows"
          >
            <option value="checkpoint-asc">Checkpoint A → Z</option>
            <option value="checkpoint-desc">Checkpoint Z → A</option>
            <option value="severity">Most severe first</option>
          </select>
        </label>
      </fieldset>
      <p data-testid="matrix-visible-count">
        Showing {shownCells} of {mutationCases.length} matrix cells in {visibleRows.length}{' '}
        checkpoint rows.
      </p>

      {visibleRows.length === 0 ? (
        <p role="status">
          No cells match the current filters. The backend reports{' '}
          {mismatches.length} mismatching cases out of {data.matrixCases.length}.
        </p>
      ) : (
        <table aria-label="Compatibility matrix, checkpoints by mutation class">
          <thead>
            <tr>
              <th scope="col">Checkpoint</th>
              {shownMutationClasses.map((m) => (
                <th scope="col" key={m}>
                  {m}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visibleRows.map((row) => (
              <tr key={row.checkpoint_id}>
                <th scope="row">{row.checkpoint_id}</th>
                {shownMutationClasses.map((m) => {
                  const c = row.cells[m]
                  return (
                    <td key={m}>
                      {c ? (
                        cellButton(c)
                      ) : (
                        <span aria-label={`${row.checkpoint_id}, ${m}, no case shown under current filters`}>
                          —
                        </span>
                      )}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <p>
        Legend: C = COMPATIBLE, MR = MIGRATION_REQUIRED, I = INCOMPATIBLE, U =
        UNVERIFIABLE. Every cell is a button — select it to open the full case
        evidence below.
      </p>

      <h3>Control cases — 24 unmodified checkpoints</h3>
      <p>
        All 24 controls are COMPATIBLE in the backend matrix (
        {controlCases.filter((c) => c.actual_class === 'COMPATIBLE').length}/
        {controlCases.length}); each opens the same evidence panel.
      </p>
      <ul>
        {controlCases.map((c) => (
          <li key={c.case_id}>
            <button
              type="button"
              onClick={() => setSelectedCaseId(c.case_id)}
              aria-label={`Control case ${c.case_id}, checkpoint ${c.checkpoint_id}, ${c.actual_class}, open evidence`}
            >
              {c.case_id}
            </button>{' '}
            — {c.checkpoint_id} — {c.actual_class}
          </li>
        ))}
      </ul>

      {selectedCaseId && (
        <CaseEvidence
          data={data}
          caseId={selectedCaseId}
          onOpenInGraph={onOpenInGraph}
          onClose={() => setSelectedCaseId(null)}
        />
      )}
    </div>
  )
}
