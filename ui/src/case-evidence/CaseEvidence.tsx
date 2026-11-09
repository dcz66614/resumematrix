// Case evidence panel for T008. Everything shown is read verbatim from the
// backend JSON (matrix case, mutation case, checkpoint, witness entry); this
// component never infers a classification, a state loss, or a tool diff.
import type { BackendData } from '../data/backend'
import { findCase, findWitness } from '../data/backend'

interface CaseEvidenceProps {
  data: BackendData
  caseId: string
  onOpenInGraph: (caseId: string) => void
  onClose: () => void
}

function ChangeDetail({ change }: { change: Record<string, unknown> }) {
  const entries = Object.entries(change).filter(([k]) => k !== 'note')
  return (
    <div>
      <p>
        <strong>Recorded change (verbatim note):</strong>{' '}
        {typeof change.note === 'string' ? change.note : '(no note recorded)'}
      </p>
      <ul>
        {entries.map(([k, v]) => (
          <li key={k}>
            <code>{k}</code>: <code>{JSON.stringify(v)}</code>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function CaseEvidence({ data, caseId, onOpenInGraph, onClose }: CaseEvidenceProps) {
  const found = findCase(data, caseId)
  const witness = findWitness(data, caseId)
  if (!found) return <p role="alert">Case {caseId} not found in backend data.</p>
  const { mutation, matrix, checkpoint } = found
  const change = mutation.change as Record<string, unknown>
  const pending = checkpoint.pending_action as Record<string, unknown>

  const toolRows: { label: string; value: string }[] = []
  if (mutation.mutation_class === 'M05_TOOL_NAME_CHANGE') {
    toolRows.push(
      { label: 'Old tool name', value: String(change.old_tool_name ?? '') },
      { label: 'New tool name', value: String(change.new_tool_name ?? '') },
      { label: 'Old operation_id', value: String(change.old_operation_id ?? '') },
      { label: 'New operation_id', value: String(change.new_operation_id ?? '') },
      { label: 'operation_id changed', value: String(change.operation_id_changed ?? '') },
      { label: 'Target node', value: String(change.target_node ?? '') },
    )
  } else if (mutation.mutation_class === 'M06_PENDING_TOOL_PARAM_CHANGE') {
    toolRows.push(
      { label: 'Target tool', value: String(change.target_tool ?? '') },
      { label: 'Target node', value: String(change.target_node ?? '') },
      { label: 'Removed parameter', value: JSON.stringify(change.removed_parameter ?? null) },
      { label: 'Added parameter', value: JSON.stringify(change.added_parameter ?? null) },
      { label: 'Renamed parameter', value: JSON.stringify(change.renamed_parameter ?? null) },
      { label: 'Mapping provided', value: String(change.mapping_provided ?? '') },
    )
  }

  return (
    <section aria-label={`Evidence for case ${caseId}`} data-testid="case-evidence">
      <h3>
        Evidence — {matrix.case_id} — {matrix.actual_class}
      </h3>
      <dl>
        <div>
          <dt>Checkpoint</dt>
          <dd>
            {checkpoint.checkpoint_id} (graph {checkpoint.graph_id} v{checkpoint.graph_version}) ·
            paused {checkpoint.paused_at} at {checkpoint.paused_node_id}
          </dd>
        </div>
        <div>
          <dt>Mutation class</dt>
          <dd>
            {matrix.mutation_class} ({mutation.mutation_code})
          </dd>
        </div>
        <div>
          <dt>Classification (backend)</dt>
          <dd>
            <strong>{matrix.actual_class}</strong> (expected {matrix.expected_class}; match:{' '}
            {matrix.match ? 'yes' : 'NO — MISMATCH'})
          </dd>
        </div>
        <div>
          <dt>First divergence (backend)</dt>
          <dd>{matrix.first_fork === null ? 'None' : matrix.first_fork}</dd>
        </div>
        {matrix.blocking_reason && (
          <div>
            <dt>Blocking reason (backend)</dt>
            <dd>{matrix.blocking_reason}</dd>
          </div>
        )}
      </dl>

      <h4>Old vs new resume path</h4>
      <p>
        Old: <code>{matrix.old_path.join(' → ') || '(empty — resume blocked)'}</code>
      </p>
      <p>
        New: <code>{matrix.new_path.join(' → ') || '(empty — resume blocked)'}</code>
      </p>
      <p>
        Path hashes (backend): old <code>{matrix.old_path_hash.slice(0, 12)}…</code>, new{' '}
        <code>{matrix.new_path_hash.slice(0, 12)}…</code>; wrong recovery node:{' '}
        {matrix.wrong_node ? 'YES' : 'no'}.
      </p>

      <h4>State differences</h4>
      {matrix.state_loss_paths.length > 0 ? (
        <p>
          State loss reported by the backend: <code>{matrix.state_loss_paths.join(', ')}</code>
        </p>
      ) : (
        <p>No state loss paths reported by the backend for this case.</p>
      )}
      {(mutation.mutation_class === 'M03_STATE_KEY_RENAME' ||
        mutation.mutation_class === 'M04_FIELD_TYPE_NARROWING') && (
        <ul>
          {mutation.mutation_class === 'M03_STATE_KEY_RENAME' && (
            <>
              <li>
                Old state key: <code>{String(change.old_state_key ?? '')}</code> → new state
                key: <code>{String(change.new_state_key ?? '')}</code>
              </li>
              <li>Mapping provided: {String(change.mapping_provided ?? '')}</li>
            </>
          )}
          {mutation.mutation_class === 'M04_FIELD_TYPE_NARROWING' && (
            <>
              <li>
                Field: <code>{String(change.field ?? '')}</code>, checkpoint value:{' '}
                <code>{JSON.stringify(change.value ?? null)}</code>
              </li>
              <li>
                Old type: <code>{JSON.stringify(change.old_type ?? null)}</code> → new type:{' '}
                <code>{JSON.stringify(change.new_type ?? null)}</code>
              </li>
              <li>
                Value satisfies new type: {String(change.value_satisfies_new_type ?? '')}
              </li>
            </>
          )}
        </ul>
      )}
      <p>
        Checkpoint state (verbatim): <code>{JSON.stringify(checkpoint.state)}</code>
      </p>

      <h4>Pending tool call and tool parameter differences</h4>
      <p>
        Pending action at pause (verbatim): <code>{JSON.stringify(pending)}</code>
      </p>
      {toolRows.length > 0 ? (
        <ul>
          {toolRows.map((r) => (
            <li key={r.label}>
              {r.label}: <code>{r.value}</code>
            </li>
          ))}
        </ul>
      ) : (
        <p>
          No tool name / tool parameter change is recorded for this mutation class
          (mutation classes M01–M04 do not change the pending tool call).
        </p>
      )}

      <h4>Migration witness</h4>
      {matrix.witness_id === null ? (
        <p>No migration witness for this case (backend witness_id is null).</p>
      ) : witness?.witness ? (
        <div>
          <p>
            Witness <code>{witness.witness.witness_id}</code> — operation{' '}
            <code>{witness.witness.operation}</code>: <code>{witness.witness.from_path}</code>{' '}
            → <code>{witness.witness.to_path}</code>
          </p>
          <p>Precondition: {witness.witness.precondition}</p>
          <p>Expected semantic effect: {witness.witness.expected_semantic_effect}</p>
          <p>
            Validated by re-run on a temporary copy: {witness.validated ? 'yes' : 'no'} ·
            minimal: {witness.minimal ? 'yes' : 'no'} ({witness.minimal_reason}) · matches
            fixture witness:{' '}
            {witness.witness_matches_fixture === null
              ? 'n/a'
              : witness.witness_matches_fixture
                ? 'yes'
                : 'NO'}
          </p>
          <p>Derivation note (backend): {witness.derivation_note}</p>
          {mutation.migration_witness && (
            <p>
              Fixture witness (MIGRATION_MUTATIONS.json): operation{' '}
              <code>{mutation.migration_witness.operation}</code>,{' '}
              <code>{mutation.migration_witness.from_path}</code> →{' '}
              <code>{mutation.migration_witness.to_path}</code>
            </p>
          )}
        </div>
      ) : (
        <p>
          Backend reports witness_id <code>{matrix.witness_id}</code> but no witness entry
          was found in WITNESS_MATRIX.json — data inconsistency, shown as-is.
        </p>
      )}

      <h4>Recorded change (full)</h4>
      <ChangeDetail change={change} />

      <p>
        <button type="button" onClick={() => onOpenInGraph(caseId)}>
          Open in graph compare
        </button>{' '}
        <button type="button" onClick={onClose}>
          Close evidence
        </button>
      </p>
    </section>
  )
}
