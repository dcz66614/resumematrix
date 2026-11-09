import { useState } from 'react'
import type { BackendData } from '../data/backend'
import { findCase } from '../data/backend'
import { deriveNewGraph, nodeStatus, firstDivergenceIndex, NODE_STATUS_TEXT } from './deriveGraph'
import { GraphView } from '../components/graph/GraphView'

interface GraphCompareProps {
  data: BackendData
  caseId: string
}

/** Side-by-side old/new graph comparison for one case.
 *  Classification, first fork, blocking reason and witness are read verbatim
 *  from the backend matrix — this component never infers them. */
export function GraphCompare({ data, caseId }: GraphCompareProps) {
  const [selectedSemanticKey, setSelectedSemanticKey] = useState<string | null>(null)
  const found = findCase(data, caseId)
  if (!found) return <p role="alert">Case {caseId} not found in backend data.</p>
  const { mutation, matrix, checkpoint, oldGraph } = found
  const derived = deriveNewGraph(oldGraph, mutation.change, mutation.mutation_class)
  const newGraph = derived.graph

  const oldNodes = oldGraph.nodes.map((node) => {
    const status = nodeStatus(node.node_id, 'old', checkpoint, matrix.old_path, derived)
    return {
      node,
      status,
      isFirstFork: matrix.first_fork === node.node_id,
      selected: selectedSemanticKey !== null && node.semantic_key === selectedSemanticKey,
    }
  })
  const newNodes = newGraph.nodes.map((node) => {
    const status = nodeStatus(node.node_id, 'new', checkpoint, matrix.new_path, derived)
    return {
      node,
      status,
      isFirstFork:
        matrix.first_fork !== null &&
        (node.node_id === matrix.first_fork || derived.renameMap.get(matrix.first_fork) === node.node_id),
      selected: selectedSemanticKey !== null && node.semantic_key === selectedSemanticKey,
    }
  })

  const forkIndex = firstDivergenceIndex(matrix.old_path, matrix.new_path)
  const pausedNode = oldGraph.nodes.find((n) => n.node_id === checkpoint.paused_node_id)
  const pendingOld = matrix.old_path.filter(
    (id) => id !== checkpoint.paused_node_id && !checkpoint.completed_path.includes(id),
  )
  const pendingNew = matrix.new_path.filter(
    (id) => !checkpoint.completed_path.includes(id) && derived.renameMap.get(checkpoint.paused_node_id) !== id,
  )

  return (
    <div className="graph-compare">
      <div className="case-header">
        <h2>
          Case {matrix.case_id} — {matrix.mutation_class}
        </h2>
        <dl>
          <div>
            <dt>Checkpoint</dt>
            <dd>{checkpoint.checkpoint_id} (graph {checkpoint.graph_id})</dd>
          </div>
          <div>
            <dt>Compatibility (backend)</dt>
            <dd>
              <strong>{matrix.actual_class}</strong> (expected {matrix.expected_class}; match:{' '}
              {matrix.match ? 'yes' : 'NO — MISMATCH'})
            </dd>
          </div>
          <div>
            <dt>Pause position</dt>
            <dd>
              {checkpoint.paused_at} at node <strong>{checkpoint.paused_node_id}</strong>
              {pausedNode ? ` (${pausedNode.kind})` : ''} · completed before pause:{' '}
              {checkpoint.completed_path.join(' → ') || 'none'} · pending action:{' '}
              {JSON.stringify(checkpoint.pending_action)}
            </dd>
          </div>
          <div>
            <dt>First divergence (backend)</dt>
            <dd>
              {matrix.first_fork === null
                ? 'None — old and new resume paths agree (or the new path is empty because resume is blocked).'
                : `Node ${matrix.first_fork} (divergence index ${forkIndex} in the resume path).`}
            </dd>
          </div>
          {matrix.blocking_reason && (
            <div>
              <dt>Blocking reason (backend)</dt>
              <dd>{matrix.blocking_reason}</dd>
            </div>
          )}
          {matrix.witness_id && (
            <div>
              <dt>Migration witness</dt>
              <dd>{matrix.witness_id}</dd>
            </div>
          )}
          {matrix.state_loss_paths.length > 0 && (
            <div>
              <dt>State loss paths</dt>
              <dd>{matrix.state_loss_paths.join(', ')}</dd>
            </div>
          )}
        </dl>
      </div>

      <div className="panels">
        <GraphView
          title="Old version graph (v1.0.0)"
          graph={oldGraph}
          nodes={oldNodes}
          pathOrder={matrix.old_path}
          selectedSemanticKey={selectedSemanticKey}
          onSelect={(_id, key) => setSelectedSemanticKey(key)}
          removed={[]}
        />
        <GraphView
          title="New version graph (v1.1.0)"
          graph={newGraph}
          nodes={newNodes}
          pathOrder={matrix.new_path.length > 0 ? matrix.new_path : matrix.old_path}
          selectedSemanticKey={selectedSemanticKey}
          onSelect={(_id, key) => setSelectedSemanticKey(key)}
          removed={derived.removedNodeIds.map((id) => ({
            nodeId: id,
            detail: 'Deleted with no replacement; resume cannot continue through it.',
          }))}
        />
      </div>

      <div className="paths">
        <section aria-label="Old resume path">
          <h3>Old resume path (Oracle, {matrix.old_path.length} steps)</h3>
          <ol>
            {matrix.old_path.map((id, i) => (
              <li key={`${id}-${i}`}>
                {id}
                {id === checkpoint.paused_node_id ? ' — pause position' : ''}
                {checkpoint.completed_path.includes(id) ? ' — already completed' : ''}
              </li>
            ))}
          </ol>
        </section>
        <section aria-label="New resume path">
          <h3>New resume path (engine, {matrix.new_path.length} steps)</h3>
          {matrix.new_path.length === 0 ? (
            <p>Empty — resume is blocked in the new version. See blocking reason above.</p>
          ) : (
            <ol>
              {matrix.new_path.map((id, i) => (
                <li key={`${id}-${i}`}>
                  {id}
                  {matrix.first_fork === id || derived.renameMap.get(matrix.first_fork ?? '') === id
                    ? ' — first divergence point'
                    : ''}
                </li>
              ))}
            </ol>
          )}
        </section>
        <section aria-label="Pending nodes">
          <h3>Pending after pause</h3>
          <p>Old version: {pendingOld.join(' → ') || 'none'}.</p>
          <p>New version: {pendingNew.join(' → ') || 'none (blocked or complete)'}. </p>
          <p>
            Status legend (text, not colour alone):{' '}
            {Object.values(NODE_STATUS_TEXT).join(' · ')}
          </p>
        </section>
      </div>
      {selectedSemanticKey && (
        <p role="status" data-testid="selection-status">
          Selected node (semantic key “{selectedSemanticKey}”) is highlighted in both graphs.
        </p>
      )}
    </div>
  )
}
