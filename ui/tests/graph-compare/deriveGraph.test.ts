import { describe, expect, it } from 'vitest'
import { deriveNewGraph, nodeStatus, firstDivergenceIndex } from '../../src/graph-compare/deriveGraph'
import type { Graph } from '../../src/data/backend'

const oldGraph: Graph = {
  graph_id: 'G01-linear',
  graph_version: '1.0.0',
  entry_node: 'start',
  nodes: [
    { node_id: 'start', kind: 'start', next: 'prepare', reads: [], writes: [], semantic_key: 'start' },
    { node_id: 'prepare', kind: 'task', next: 'tool.lookup', reads: [], writes: [], semantic_key: 'prepare' },
    { node_id: 'tool.lookup', kind: 'tool', next: 'task.finalize', reads: [], writes: [], semantic_key: 'lookup' },
    { node_id: 'task.finalize', kind: 'task', next: 'terminal', reads: [], writes: [], semantic_key: 'finalize' },
    { node_id: 'terminal', kind: 'terminal', next: null, reads: [], writes: [], semantic_key: 'terminal' },
  ],
  edges: [
    { from: 'start', to: 'prepare' },
    { from: 'prepare', to: 'tool.lookup' },
    { from: 'tool.lookup', to: 'task.finalize' },
    { from: 'task.finalize', to: 'terminal' },
  ],
}

const checkpoint = { completed_path: ['start'], paused_node_id: 'prepare' }

describe('deriveNewGraph', () => {
  it('M01 renames the node id and rewires edges/next pointers', () => {
    const d = deriveNewGraph(oldGraph, { old_node_id: 'prepare', new_node_id: 'prepare.v2' }, 'M01_NODE_RENAME')
    expect(d.graph.nodes.map((n) => n.node_id)).toEqual([
      'start', 'prepare.v2', 'tool.lookup', 'task.finalize', 'terminal',
    ])
    expect(d.graph.edges).toContainEqual({ from: 'start', to: 'prepare.v2' })
    expect(d.graph.edges).toContainEqual({ from: 'prepare.v2', to: 'tool.lookup' })
    expect(d.renameMap.get('prepare')).toBe('prepare.v2')
    expect(d.changes.get('prepare.v2')?.kind).toBe('renamed')
    // frozen old graph untouched
    expect(oldGraph.nodes[1].node_id).toBe('prepare')
  })

  it('M02 with a replacement swaps the id and keeps the semantic key', () => {
    const d = deriveNewGraph(
      oldGraph,
      { target_node: 'prepare', replacement_node: 'prepare.replacement' },
      'M02_NODE_DELETE',
    )
    expect(d.graph.nodes.map((n) => n.node_id)).toContain('prepare.replacement')
    expect(d.graph.nodes.find((n) => n.node_id === 'prepare.replacement')?.semantic_key).toBe('prepare')
    expect(d.changes.get('prepare.replacement')?.kind).toBe('replacement')
    expect(d.removedNodeIds).toEqual([])
  })

  it('M02 without a replacement removes the node and rewires predecessors to successors', () => {
    const d = deriveNewGraph(oldGraph, { target_node: 'prepare', replacement_node: null }, 'M02_NODE_DELETE')
    expect(d.graph.nodes.map((n) => n.node_id)).not.toContain('prepare')
    expect(d.graph.edges).toContainEqual({ from: 'start', to: 'tool.lookup' })
    expect(d.removedNodeIds).toEqual(['prepare'])
  })

  it('M05 only records a tool rename; topology is unchanged', () => {
    const d = deriveNewGraph(
      oldGraph,
      { target_node: 'tool.lookup', old_tool_name: 'lookup', new_tool_name: 'find_item' },
      'M05_TOOL_NAME_CHANGE',
    )
    expect(d.graph.nodes.map((n) => n.node_id)).toEqual(oldGraph.nodes.map((n) => n.node_id))
    expect(d.changes.get('tool.lookup')?.kind).toBe('tool-renamed')
  })

  it('M03/M04/M06/CONTROL leave the graph unchanged', () => {
    for (const cls of ['M03_STATE_KEY_RENAME', 'M04_FIELD_TYPE_NARROWING', 'M06_PENDING_TOOL_PARAM_CHANGE', 'CONTROL']) {
      const d = deriveNewGraph(oldGraph, {}, cls)
      expect(d.graph.nodes.map((n) => n.node_id)).toEqual(oldGraph.nodes.map((n) => n.node_id))
      expect(d.graph.edges).toEqual(oldGraph.edges)
      expect(d.removedNodeIds).toEqual([])
    }
  })
})

describe('nodeStatus', () => {
  it('old side: completed / paused / pending / not-on-path', () => {
    const d = deriveNewGraph(oldGraph, {}, 'CONTROL')
    const oldPath = ['prepare', 'tool.lookup', 'task.finalize', 'terminal']
    expect(nodeStatus('start', 'old', checkpoint, oldPath, d)).toBe('completed')
    expect(nodeStatus('prepare', 'old', checkpoint, oldPath, d)).toBe('paused')
    expect(nodeStatus('tool.lookup', 'old', checkpoint, oldPath, d)).toBe('pending')
  })

  it('new side: blocked when the new trace is empty', () => {
    const d = deriveNewGraph(oldGraph, {}, 'CONTROL')
    expect(nodeStatus('prepare', 'new', checkpoint, [], d)).toBe('blocked')
  })

  it('new side: renamed node reports renamed, not pending', () => {
    const d = deriveNewGraph(oldGraph, { old_node_id: 'prepare', new_node_id: 'prepare.v2' }, 'M01_NODE_RENAME')
    expect(nodeStatus('prepare.v2', 'new', checkpoint, ['prepare.v2', 'tool.lookup'], d)).toBe('renamed')
  })
})

describe('firstDivergenceIndex', () => {
  it('returns -1 for identical paths and empty new path', () => {
    expect(firstDivergenceIndex(['a', 'b'], ['a', 'b'])).toBe(-1)
    expect(firstDivergenceIndex(['a', 'b'], [])).toBe(-1)
  })
  it('returns the first differing index', () => {
    expect(firstDivergenceIndex(['prepare', 'tool.lookup'], ['prepare.replacement', 'tool.lookup'])).toBe(0)
    expect(firstDivergenceIndex(['a', 'b', 'c'], ['a', 'b'])).toBe(2)
  })
})
