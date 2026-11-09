// Trace conformance: every graph node the UI renders must match a node in
// the backend trace. For all 144 matrix cases + 24 controls' checkpoints:
//  - every node in old_path exists in the old graph
//  - every node in new_path exists in the derived new graph
//  - every completed/paused node exists in the old graph
//  - backend first_fork (when non-null) is the node where the traces diverge
//    or a node removed/renamed by the mutation
//  - backend actual_class equals the frozen expected_class (match === true)
import { describe, expect, it } from 'vitest'
import matrixJson from '../../public/data/COMPATIBILITY_MATRIX.json'
import goldensJson from '../../public/data/CHECKPOINT_GOLDENS.json'
import mutationsJson from '../../public/data/MIGRATION_MUTATIONS.json'
import witnessJson from '../../public/data/WITNESS_MATRIX.json'
import { deriveNewGraph } from '../../src/graph-compare/deriveGraph'
import type { BackendData } from '../../src/data/backend'

const data: BackendData = {
  graphs: goldensJson.graphs as BackendData['graphs'],
  checkpoints: goldensJson.checkpoints as BackendData['checkpoints'],
  mutationCases: mutationsJson.mutation_cases as BackendData['mutationCases'],
  controlCases: mutationsJson.control_cases as BackendData['controlCases'],
  matrixCases: matrixJson.cases as BackendData['matrixCases'],
  witnessCases: witnessJson.cases as BackendData['witnessCases'],
}

describe('trace conformance (UI nodes vs backend traces)', () => {
  it('loads 168 matrix cases (144 mutations + 24 controls), 24 checkpoints, 4 graphs', () => {
    expect(data.matrixCases).toHaveLength(168)
    expect(data.checkpoints).toHaveLength(24)
    expect(data.graphs).toHaveLength(4)
    expect(data.mutationCases).toHaveLength(144)
    expect(data.controlCases).toHaveLength(24)
  })

  it('every old_path node exists in the old graph; every new_path node exists in the derived new graph', () => {
    const problems: string[] = []
    for (const mc of data.matrixCases) {
      const cp = data.checkpoints.find((c) => c.checkpoint_id === mc.checkpoint_id)!
      const oldGraph = data.graphs.find((g) => g.graph_id === cp.graph_id)!
      const mutation =
        data.mutationCases.find((m) => m.case_id === mc.case_id) ??
        data.controlCases.find((m) => m.case_id === mc.case_id)!
      const derived = deriveNewGraph(oldGraph, mutation.change, mutation.mutation_class)
      const oldIds = new Set(oldGraph.nodes.map((n) => n.node_id))
      const newIds = new Set(derived.graph.nodes.map((n) => n.node_id))
      for (const id of mc.old_path) if (!oldIds.has(id)) problems.push(`${mc.case_id}: old_path ${id} missing from old graph`)
      for (const id of mc.new_path) if (!newIds.has(id)) problems.push(`${mc.case_id}: new_path ${id} missing from derived new graph`)
      for (const id of cp.completed_path) if (!oldIds.has(id)) problems.push(`${mc.case_id}: completed ${id} missing`)
      if (!oldIds.has(cp.paused_node_id)) problems.push(`${mc.case_id}: paused ${cp.paused_node_id} missing`)
    }
    expect(problems).toEqual([])
  })

  it('backend classification matches the frozen expected label for all 168 cases', () => {
    const mismatches = data.matrixCases.filter((c) => !c.match || c.actual_class !== c.expected_class)
    expect(mismatches.map((c) => c.case_id)).toEqual([])
  })

  it('first_fork, when present, is an old-path node, the paused node, or a mutated node', () => {
    const problems: string[] = []
    for (const mc of data.matrixCases) {
      if (mc.first_fork === null) continue
      const cp = data.checkpoints.find((c) => c.checkpoint_id === mc.checkpoint_id)!
      const oldGraph = data.graphs.find((g) => g.graph_id === cp.graph_id)!
      const mutation =
        data.mutationCases.find((m) => m.case_id === mc.case_id) ??
        data.controlCases.find((m) => m.case_id === mc.case_id)!
      const derived = deriveNewGraph(oldGraph, mutation.change, mutation.mutation_class)
      // first_fork is the node where resume diverges; it can be the paused
      // node itself even when old_path starts after it (e.g. AFTER_NODE).
      const known = new Set([
        ...mc.old_path,
        cp.paused_node_id,
        ...derived.removedNodeIds,
        ...(mutation.change.old_node_id ? [mutation.change.old_node_id] : []),
      ])
      if (!known.has(mc.first_fork)) problems.push(`${mc.case_id}: first_fork ${mc.first_fork} not in old path / paused node / mutated nodes`)
    }
    expect(problems).toEqual([])
  })

  it('backend class distribution is COMPATIBLE 72 / MIGRATION_REQUIRED 48 / INCOMPATIBLE 48 across the 168 cases', () => {
    const counts: Record<string, number> = {}
    for (const c of data.matrixCases) counts[c.actual_class] = (counts[c.actual_class] ?? 0) + 1
    // Distribution is whatever the backend reports; record it, do not invent.
    // 72 COMPATIBLE = 48 mutation cases + 24 unmodified controls.
    expect(counts['COMPATIBLE']).toBe(72)
    expect(counts['MIGRATION_REQUIRED']).toBe(48)
    expect(counts['INCOMPATIBLE']).toBe(48)
    expect(Object.values(counts).reduce((a, b) => a + b, 0)).toBe(168)
  })
})
