import { useEffect, useState } from 'react'
import { loadBackendData, type BackendData } from './data/backend'
import { GraphCompare } from './graph-compare/GraphCompare'
import { CompatibilityMatrix } from './compatibility-matrix/CompatibilityMatrix'

type View = 'graph' | 'matrix'

export function App() {
  const [data, setData] = useState<BackendData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [caseId, setCaseId] = useState('CASE-CP-G01-P01-M01')
  const [view, setView] = useState<View>('graph')

  useEffect(() => {
    loadBackendData().then(setData).catch((e: unknown) => setError(String(e)))
  }, [])

  if (error) return <main role="alert">Failed to load backend data: {error}</main>
  if (!data) return <main>Loading backend data…</main>

  const allCases = [...data.matrixCases]
  return (
    <main>
      <header>
        <h1>ResumeMatrix — Compatibility Lab (T007 + T008)</h1>
        <p>
          Old/new graph compare and the 24 × 6 compatibility matrix for one frozen
          backend run. Classification, paths, state loss and witnesses come verbatim
          from the backend JSON; the UI infers nothing. USER_VALUE_NOT_MEASURED.
        </p>
        <nav aria-label="Views">
          <button
            type="button"
            aria-pressed={view === 'graph'}
            onClick={() => setView('graph')}
          >
            Graph compare
          </button>{' '}
          <button
            type="button"
            aria-pressed={view === 'matrix'}
            onClick={() => setView('matrix')}
          >
            Compatibility matrix
          </button>
        </nav>
        <p>
          {allCases.length} cases loaded (144 mutations + 24 controls) · {data.checkpoints.length} checkpoints ·{' '}
          {data.graphs.length} graph templates · {data.witnessCases.length} witness entries.
        </p>
      </header>
      {view === 'graph' ? (
        <>
          <label>
            Case:{' '}
            <select value={caseId} onChange={(e) => setCaseId(e.target.value)} aria-label="Select case">
              {allCases.map((c) => (
                <option key={c.case_id} value={c.case_id}>
                  {c.case_id} — {c.mutation_class} — {c.actual_class}
                </option>
              ))}
            </select>
          </label>
          <GraphCompare data={data} caseId={caseId} />
        </>
      ) : (
        <CompatibilityMatrix
          data={data}
          onOpenInGraph={(id) => {
            setCaseId(id)
            setView('graph')
          }}
        />
      )}
      <footer>
        <p>
          Data: copies of artifacts/s0/COMPATIBILITY_MATRIX.json,
          fixtures/s0/CHECKPOINT_GOLDENS.json, fixtures/s0/MIGRATION_MUTATIONS.json
          and artifacts/witness/WITNESS_MATRIX.json (byte-identical; see ui/README.md).
          USER_VALUE_NOT_MEASURED.
        </p>
      </footer>
    </main>
  )
}
