import type { KeyboardEvent } from 'react'
import type { Graph, GraphNode } from '../../data/backend'
import { layoutGraph, svgSize, NODE_W, NODE_H } from './layout'
import { NODE_STATUS_TEXT, type NodeStatus } from '../../graph-compare/deriveGraph'

export interface GraphViewNode {
  node: GraphNode
  status: NodeStatus
  /** true when this node is the backend-reported first fork */
  isFirstFork: boolean
  /** true when this node is selected (synchronised across both panels) */
  selected: boolean
}

interface GraphViewProps {
  title: string
  graph: Graph
  nodes: GraphViewNode[]
  /** node ids in resume-path order, for Arrow-key navigation */
  pathOrder: string[]
  selectedSemanticKey: string | null
  onSelect: (nodeId: string, semanticKey: string) => void
  /** removed nodes (old side only for M02 without replacement) */
  removed?: { nodeId: string; detail: string }[]
}

// Fill + pattern per status. Colour is NEVER the only signal: every node
// carries a text status line and a text marker, and a text list below the SVG
// repeats the same information.
export const STATUS_FILL: Record<NodeStatus, string> = {
  completed: '#d9ead3',
  paused: '#fff2cc',
  pending: '#ffffff',
  'not-on-resume-path': '#efefef',
  renamed: '#d0e0f3',
  replacement: '#d0e0f3',
  'tool-renamed': '#d0e0f3',
  removed: '#f4cccc',
  blocked: '#f4cccc',
}

// Short in-diagram label; the full status sentence lives in the text node
// list below the SVG (and in the node's aria-label), so nothing is lost.
export const STATUS_SHORT: Record<NodeStatus, string> = {
  completed: 'Completed',
  paused: 'PAUSED HERE',
  pending: 'Pending',
  'not-on-resume-path': 'Not on path',
  renamed: 'Renamed',
  replacement: 'Replacement',
  'tool-renamed': 'Tool renamed',
  removed: 'Removed',
  blocked: 'Blocked',
}

export function statusMarker(status: NodeStatus): string {
  switch (status) {
    case 'completed':
      return '✓'
    case 'paused':
      return '⏸'
    case 'pending':
      return '→'
    case 'renamed':
    case 'replacement':
    case 'tool-renamed':
      return '✎'
    case 'removed':
    case 'blocked':
      return '✕'
    default:
      return '·'
  }
}

function onNodeKeyDown(
  e: KeyboardEvent<SVGGElement>,
  nodeId: string,
  pathOrder: string[],
  focusNode: (id: string) => void,
) {
  const idx = pathOrder.indexOf(nodeId)
  if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {
    e.preventDefault()
    const next = pathOrder[Math.min(pathOrder.length - 1, idx + 1)]
    if (next) focusNode(next)
  } else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {
    e.preventDefault()
    const prev = pathOrder[Math.max(0, idx - 1)]
    if (prev) focusNode(prev)
  }
}

export function GraphView({ title, graph, nodes, pathOrder, onSelect, removed }: GraphViewProps) {
  const placed = layoutGraph(graph)
  const { width, height } = svgSize(placed)
  const byId = new Map(nodes.map((n) => [n.node.node_id, n]))
  const focusNode = (id: string) => {
    // Node ids contain only [A-Za-z0-9._-], safe inside a quoted selector.
    document.querySelector<SVGGElement>(`[data-node-id="${id}"]`)?.focus()
  }

  return (
    <section aria-label={title} className="graph-panel">
      <h2>{title}</h2>
      <p className="graph-meta">
        Graph {graph.graph_id} · version {graph.graph_version} · {graph.nodes.length} nodes ·{' '}
        {graph.edges.length} edges
      </p>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        role="group"
        aria-label={`${title}: node diagram. The text list below repeats every node and status.`}
      >
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#555" />
          </marker>
        </defs>
        {graph.edges.map((e, i) => {
          const a = placed.get(e.from)
          const b = placed.get(e.to)
          if (!a || !b) return null
          const x1 = a.x + NODE_W
          const y1 = a.y + NODE_H / 2
          const x2 = b.x
          const y2 = b.y + NODE_H / 2
          const midX = (x1 + x2) / 2
          return (
            <g key={`${e.from}->${e.to}-${i}`}>
              <path
                d={`M ${x1} ${y1} C ${midX} ${y1}, ${midX} ${y2}, ${x2} ${y2}`}
                fill="none"
                stroke="#555"
                strokeWidth={1.5}
                markerEnd="url(#arrow)"
              />
              {e.condition !== undefined && (
                <text x={midX} y={(y1 + y2) / 2 - 4} fontSize={11} textAnchor="middle" fill="#333">
                  {`if ${e.condition}`}
                </text>
              )}
            </g>
          )
        })}
        {nodes.map(({ node, status, isFirstFork, selected }) => {
          const p = placed.get(node.node_id)
          if (!p) return null
          return (
            <g
              key={node.node_id}
              data-node-id={node.node_id}
              tabIndex={0}
              role="button"
              aria-label={`${node.node_id} (${node.kind}). Status: ${NODE_STATUS_TEXT[status]}.${isFirstFork ? ' First divergence point.' : ''}${selected ? ' Selected.' : ''}`}
              onClick={() => onSelect(node.node_id, node.semantic_key)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  onSelect(node.node_id, node.semantic_key)
                } else {
                  onNodeKeyDown(e, node.node_id, pathOrder, focusNode)
                }
              }}
              style={{ cursor: 'pointer', outline: selected ? '3px solid #000' : undefined }}
            >
              <rect
                x={p.x}
                y={p.y}
                width={NODE_W}
                height={NODE_H}
                rx={6}
                fill={STATUS_FILL[status]}
                stroke={selected ? '#000' : isFirstFork ? '#b00000' : '#555'}
                strokeWidth={selected || isFirstFork ? 2.5 : 1.5}
                strokeDasharray={isFirstFork ? '6 3' : undefined}
              />
              <text x={p.x + 10} y={p.y + 22} fontSize={13} fontWeight="bold" fill="#111">
                {statusMarker(status)} {node.node_id}
              </text>
              <text x={p.x + 10} y={p.y + 40} fontSize={11} fill="#333">
                {node.kind}
                {isFirstFork ? ' · FIRST FORK' : ''}
              </text>
              <text x={p.x + 10} y={p.y + 56} fontSize={11} fill="#333">
                {STATUS_SHORT[status]}
              </text>
            </g>
          )
        })}
      </svg>
      {removed && removed.length > 0 && (
        <p className="removed-note" role="note">
          Removed in the new version: {removed.map((r) => `${r.nodeId} — ${r.detail}`).join('; ')}
        </p>
      )}
      <ul className="node-list">
        {nodes.map(({ node, status, isFirstFork }) => (
          <li key={node.node_id}>
            <strong>{node.node_id}</strong> ({node.kind}) — {NODE_STATUS_TEXT[status]}
            {isFirstFork ? ' — FIRST DIVERGENCE POINT' : ''}
          </li>
        ))}
      </ul>
    </section>
  )
}
