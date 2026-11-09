// Deterministic layered layout: x = BFS depth from the entry node,
// y = order within the layer. No force simulation, no randomness — the same
// graph always renders at the same coordinates on both sides, so old/new
// panels stay visually aligned (synchronised positioning).

import type { Graph } from '../../data/backend'

export interface PlacedNode {
  nodeId: string
  x: number
  y: number
  depth: number
}

export const NODE_W = 200
export const NODE_H = 76
export const LAYER_X = 235
export const LAYER_Y = 100

export function layoutGraph(graph: Graph): Map<string, PlacedNode> {
  const depth = new Map<string, number>()
  const queue: string[] = [graph.entry_node]
  depth.set(graph.entry_node, 0)
  const adjacency = new Map<string, string[]>()
  for (const e of graph.edges) {
    if (!adjacency.has(e.from)) adjacency.set(e.from, [])
    adjacency.get(e.from)!.push(e.to)
  }
  while (queue.length > 0) {
    const cur = queue.shift()!
    for (const nxt of adjacency.get(cur) ?? []) {
      if (!depth.has(nxt)) {
        depth.set(nxt, depth.get(cur)! + 1)
        queue.push(nxt)
      }
    }
  }
  // Any node unreachable from the entry still gets a place (last layer).
  const maxDepth = depth.size > 0 ? Math.max(...depth.values()) : 0
  for (const n of graph.nodes) {
    if (!depth.has(n.node_id)) depth.set(n.node_id, maxDepth + 1)
  }
  const layers = new Map<number, string[]>()
  for (const n of graph.nodes) {
    const d = depth.get(n.node_id)!
    if (!layers.has(d)) layers.set(d, [])
    layers.get(d)!.push(n.node_id)
  }
  const placed = new Map<string, PlacedNode>()
  for (const [d, ids] of [...layers.entries()].sort((a, b) => a[0] - b[0])) {
    ids.forEach((id, i) => {
      placed.set(id, { nodeId: id, x: 20 + d * LAYER_X, y: 20 + i * LAYER_Y, depth: d })
    })
  }
  return placed
}

export function svgSize(placed: Map<string, PlacedNode>): { width: number; height: number } {
  let w = 0
  let h = 0
  for (const p of placed.values()) {
    w = Math.max(w, p.x + NODE_W)
    h = Math.max(h, p.y + NODE_H)
  }
  return { width: w + 20, height: h + 20 }
}
