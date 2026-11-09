// Derives the NEW-version graph from the OLD-version graph plus the backend
// mutation `change` object. This is a mechanical graph edit (rename / delete /
// replace a node id, relabel a tool); it never touches classification, which
// always comes verbatim from COMPATIBILITY_MATRIX.json.
//
// The backend stores no separate "new graph" file: the new graph is exactly
// the old graph with the single recorded mutation applied (see
// fixtures/s0/MIGRATION_MUTATIONS.json `change` per case).

import type { Graph, GraphNode, MutationChange } from '../data/backend'

export type NodeChangeKind = 'unchanged' | 'renamed' | 'deleted' | 'replacement' | 'tool-renamed'

export interface DerivedGraph {
  graph: Graph
  /** node_id in the new graph -> how it differs from the old graph */
  changes: Map<string, { kind: NodeChangeKind; detail: string }>
  /** node_ids present in the old graph but absent in the new graph */
  removedNodeIds: string[]
  /** old node_id -> new node_id for renamed nodes */
  renameMap: Map<string, string>
}

function rewriteRef(id: string | null, renameMap: Map<string, string>): string | null {
  if (id === null) return null
  return renameMap.get(id) ?? id
}

export function deriveNewGraph(oldGraph: Graph, change: MutationChange, mutationClass: string): DerivedGraph {
  const changes = new Map<string, { kind: NodeChangeKind; detail: string }>()
  const removedNodeIds: string[] = []
  const renameMap = new Map<string, string>()

  // Deep copy so the frozen old graph is never mutated.
  let nodes: GraphNode[] = JSON.parse(JSON.stringify(oldGraph.nodes)) as GraphNode[]
  let edges = JSON.parse(JSON.stringify(oldGraph.edges)) as Graph['edges']

  if (mutationClass === 'M01_NODE_RENAME' && change.old_node_id && change.new_node_id) {
    renameMap.set(change.old_node_id, change.new_node_id)
    nodes = nodes.map((n) =>
      n.node_id === change.old_node_id ? { ...n, node_id: change.new_node_id as string } : n,
    )
    nodes = nodes.map((n) => ({
      ...n,
      next: rewriteRef(n.next, renameMap),
      branches: n.branches
        ? Object.fromEntries(Object.entries(n.branches).map(([k, v]) => [k, renameMap.get(v) ?? v]))
        : undefined,
    }))
    edges = edges.map((e) => ({
      ...e,
      from: renameMap.get(e.from) ?? e.from,
      to: renameMap.get(e.to) ?? e.to,
    }))
    changes.set(change.new_node_id, {
      kind: 'renamed',
      detail: `Renamed from ${change.old_node_id} (semantic key unchanged).`,
    })
  } else if (mutationClass === 'M02_NODE_DELETE' && change.target_node) {
    const target = change.target_node
    const targetNode = nodes.find((n) => n.node_id === target)
    const successors: string[] = []
    if (targetNode?.next) successors.push(targetNode.next)
    if (targetNode?.branches) successors.push(...Object.values(targetNode.branches))
    if (change.replacement_node) {
      // Replacement keeps the target's kind/reads/writes/semantic key; only the id changes.
      nodes = nodes.map((n) =>
        n.node_id === target ? { ...n, node_id: change.replacement_node as string } : n,
      )
      nodes = nodes.map((n) => ({
        ...n,
        next: n.next === target ? (change.replacement_node as string) : n.next,
        branches: n.branches
          ? Object.fromEntries(
              Object.entries(n.branches).map(([k, v]) => [k, v === target ? (change.replacement_node as string) : v]),
            )
          : undefined,
      }))
      edges = edges.map((e) => ({
        ...e,
        from: e.from === target ? (change.replacement_node as string) : e.from,
        to: e.to === target ? (change.replacement_node as string) : e.to,
      }))
      changes.set(change.replacement_node, {
        kind: 'replacement',
        detail: `Replacement for deleted node ${target} (same semantic key).`,
      })
    } else {
      // No replacement: drop the node and rewire each predecessor to its successors.
      const predecessors = nodes.filter(
        (n) => n.next === target || (n.branches && Object.values(n.branches).includes(target)),
      )
      nodes = nodes.filter((n) => n.node_id !== target)
      for (const p of predecessors) {
        const pNode = nodes.find((n) => n.node_id === p.node_id)
        if (!pNode) continue
        if (pNode.next === target) pNode.next = successors[0] ?? null
        if (pNode.branches) {
          for (const [k, v] of Object.entries(pNode.branches)) {
            if (v === target) pNode.branches[k] = successors[0] ?? ''
          }
        }
      }
      edges = edges.filter((e) => e.from !== target && e.to !== target)
      for (const p of predecessors) {
        for (const s of successors) {
          if (s && !edges.some((e) => e.from === p.node_id && e.to === s)) {
            edges.push({ from: p.node_id, to: s })
          }
        }
      }
      removedNodeIds.push(target)
    }
  } else if (
    mutationClass === 'M05_TOOL_NAME_CHANGE' &&
    change.target_node &&
    change.old_tool_name &&
    change.new_tool_name
  ) {
    changes.set(change.target_node, {
      kind: 'tool-renamed',
      detail: `Tool renamed ${change.old_tool_name} → ${change.new_tool_name} (operation_id unchanged).`,
    })
  }
  // M03 (state key rename), M04 (field type narrowing), M06 (tool param
  // change) and CONTROL leave the graph topology unchanged.

  const entry = renameMap.get(oldGraph.entry_node) ?? oldGraph.entry_node
  return {
    graph: { ...oldGraph, entry_node: entry, nodes, edges, graph_version: '1.1.0' },
    changes,
    removedNodeIds,
    renameMap,
  }
}

/** Text status of a node on one side of the comparison. Status is derived
 *  only from backend data (checkpoint completed/paused fields, backend
 *  old_path/new_path traces, the derived-graph change map). */
export type NodeStatus =
  | 'completed'
  | 'paused'
  | 'pending'
  | 'not-on-resume-path'
  | 'renamed'
  | 'replacement'
  | 'tool-renamed'
  | 'removed'
  | 'blocked'

export const NODE_STATUS_TEXT: Record<NodeStatus, string> = {
  completed: 'Completed before pause',
  paused: 'Paused here (checkpoint pause position)',
  pending: 'Pending — on resume path, not yet executed',
  'not-on-resume-path': 'Not on resume path',
  renamed: 'Renamed in new version',
  replacement: 'Replacement node in new version',
  'tool-renamed': 'Tool renamed in new version',
  removed: 'Removed in new version',
  blocked: 'Resume blocked — no new path (see blocking reason)',
}

export function nodeStatus(
  nodeId: string,
  side: 'old' | 'new',
  checkpoint: { completed_path: string[]; paused_node_id: string },
  tracePath: string[],
  derived: DerivedGraph,
): NodeStatus {
  if (side === 'old') {
    if (checkpoint.completed_path.includes(nodeId)) return 'completed'
    if (nodeId === checkpoint.paused_node_id) return 'paused'
    if (tracePath.includes(nodeId)) return 'pending'
    return 'not-on-resume-path'
  }
  const change = derived.changes.get(nodeId)
  if (change?.kind === 'renamed') return 'renamed'
  if (change?.kind === 'replacement') return 'replacement'
  if (change?.kind === 'tool-renamed') return 'tool-renamed'
  if (tracePath.length === 0) return 'blocked'
  // A renamed node keeps its trace position under the new id; the trace
  // itself is the authority for pending/completed.
  if (checkpoint.completed_path.includes(nodeId)) return 'completed'
  if (tracePath.includes(nodeId)) return 'pending'
  return 'not-on-resume-path'
}

/** First divergence between the backend old/new traces. The displayed
 *  "first fork" node itself always comes from the backend `first_fork`
 *  field; this helper only finds the index where the two trace lists first
 *  differ, for positioning the marker. Returns -1 when the traces agree
 *  (or the new trace is empty, i.e. blocked). */
export function firstDivergenceIndex(oldPath: string[], newPath: string[]): number {
  if (newPath.length === 0) return -1
  const n = Math.min(oldPath.length, newPath.length)
  for (let i = 0; i < n; i++) {
    if (oldPath[i] !== newPath[i]) return i
  }
  return oldPath.length === newPath.length ? -1 : n
}
