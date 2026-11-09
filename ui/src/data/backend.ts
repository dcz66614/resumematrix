// Backend JSON types. Field names mirror the frozen backend JSON exactly
// (fixtures/s0/CHECKPOINT_GOLDENS.json, fixtures/s0/MIGRATION_MUTATIONS.json,
// artifacts/s0/COMPATIBILITY_MATRIX.json). The UI never invents a field and
// never infers a compatibility classification: classification, first_fork,
// blocking_reason and witness_id are always read verbatim from the matrix.

export type CompatibilityClass =
  | 'COMPATIBLE'
  | 'MIGRATION_REQUIRED'
  | 'INCOMPATIBLE'
  | 'UNVERIFIABLE'

export interface GraphNode {
  node_id: string
  kind: string
  next: string | null
  branches?: Record<string, string>
  reads: string[]
  writes: string[]
  semantic_key: string
}

export interface GraphEdge {
  from: string
  to: string
  condition?: string
}

export interface Graph {
  graph_id: string
  graph_version: string
  entry_node: string
  nodes: GraphNode[]
  edges: GraphEdge[]
}

export interface Checkpoint {
  checkpoint_id: string
  graph_id: string
  graph_version: string
  completed_path: string[]
  paused_at: string
  paused_node_id: string
  pending_action: Record<string, unknown>
  run_id: string
  state: Record<string, unknown>
}

export interface MutationChange {
  target_node?: string
  old_node_id?: string
  new_node_id?: string
  replacement_node?: string | null
  old_tool_name?: string
  new_tool_name?: string
  old_state_key?: string
  new_state_key?: string
  [key: string]: unknown
}

export interface MutationCase {
  case_id: string
  checkpoint_id: string
  mutation_class: string
  mutation_code: string
  expected_class: CompatibilityClass
  change: MutationChange
  blocking_reason?: string | null
  migration_witness?: {
    witness_id: string
    operation: string
    from_path: string
    to_path: string
    precondition: string
    expected_semantic_effect: string
  } | null
  new_contract_ref: { graph_version: string; state_schema_version: string }
}

export interface MatrixCase {
  case_id: string
  checkpoint_id: string
  mutation_class: string
  expected_class: CompatibilityClass
  actual_class: CompatibilityClass
  match: boolean
  first_fork: string | null
  blocking_reason: string | null
  witness_id: string | null
  old_path: string[]
  new_path: string[]
  old_path_hash: string
  new_path_hash: string
  state_loss_paths: string[]
  wrong_node: boolean
}

export interface WitnessEntry {
  case_id: string
  checkpoint_id: string
  mutation_class: string
  expected_class: CompatibilityClass
  actual_class: CompatibilityClass
  match: boolean
  raw_status: string
  raw_exact_equal: boolean
  derivation_note: string
  reason: string
  minimal: boolean
  minimal_reason: string
  validated: boolean | null
  witness_matches_fixture: boolean | null
  witness: {
    witness_id: string
    operation: string
    from_path: string
    to_path: string
    precondition: string
    expected_semantic_effect: string
    checkpoint_id: string
    mutation_class: string
  } | null
  fixture_witness: { operation: string; from_path: string; to_path: string } | null
}

export interface BackendData {
  graphs: Graph[]
  checkpoints: Checkpoint[]
  mutationCases: MutationCase[]
  controlCases: MutationCase[]
  matrixCases: MatrixCase[]
  witnessCases: WitnessEntry[]
}

export async function loadBackendData(): Promise<BackendData> {
  const [goldens, mutations, matrix, witnesses] = await Promise.all([
    fetch('/data/CHECKPOINT_GOLDENS.json').then((r) => {
      if (!r.ok) throw new Error(`CHECKPOINT_GOLDENS.json: HTTP ${r.status}`)
      return r.json()
    }),
    fetch('/data/MIGRATION_MUTATIONS.json').then((r) => {
      if (!r.ok) throw new Error(`MIGRATION_MUTATIONS.json: HTTP ${r.status}`)
      return r.json()
    }),
    fetch('/data/COMPATIBILITY_MATRIX.json').then((r) => {
      if (!r.ok) throw new Error(`COMPATIBILITY_MATRIX.json: HTTP ${r.status}`)
      return r.json()
    }),
    fetch('/data/WITNESS_MATRIX.json').then((r) => {
      if (!r.ok) throw new Error(`WITNESS_MATRIX.json: HTTP ${r.status}`)
      return r.json()
    }),
  ])
  return {
    graphs: goldens.graphs as Graph[],
    checkpoints: goldens.checkpoints as Checkpoint[],
    mutationCases: mutations.mutation_cases as MutationCase[],
    controlCases: mutations.control_cases as MutationCase[],
    matrixCases: matrix.cases as MatrixCase[],
    witnessCases: witnesses.cases as WitnessEntry[],
  }
}

export function findWitness(data: BackendData, caseId: string): WitnessEntry | null {
  return data.witnessCases.find((w) => w.case_id === caseId) ?? null
}

export function findCase(
  data: BackendData,
  caseId: string,
): { mutation: MutationCase; matrix: MatrixCase; checkpoint: Checkpoint; oldGraph: Graph } | null {
  const matrix = data.matrixCases.find((c) => c.case_id === caseId)
  const mutation =
    data.mutationCases.find((c) => c.case_id === caseId) ??
    data.controlCases.find((c) => c.case_id === caseId)
  if (!matrix || !mutation) return null
  const checkpoint = data.checkpoints.find((c) => c.checkpoint_id === matrix.checkpoint_id)
  const oldGraph = data.graphs.find((g) => g.graph_id === checkpoint?.graph_id)
  if (!checkpoint || !oldGraph) return null
  return { mutation, matrix, checkpoint, oldGraph }
}
