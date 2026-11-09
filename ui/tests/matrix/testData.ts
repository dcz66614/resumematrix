// Shared real-backend-data loader for T008 component tests (not a test file).
import matrixJson from '../../public/data/COMPATIBILITY_MATRIX.json'
import goldensJson from '../../public/data/CHECKPOINT_GOLDENS.json'
import mutationsJson from '../../public/data/MIGRATION_MUTATIONS.json'
import witnessJson from '../../public/data/WITNESS_MATRIX.json'
import type { BackendData } from '../../src/data/backend'

export function loadRealData(): BackendData {
  return {
    graphs: goldensJson.graphs as BackendData['graphs'],
    checkpoints: goldensJson.checkpoints as BackendData['checkpoints'],
    mutationCases: mutationsJson.mutation_cases as BackendData['mutationCases'],
    controlCases: mutationsJson.control_cases as BackendData['controlCases'],
    matrixCases: matrixJson.cases as BackendData['matrixCases'],
    witnessCases: witnessJson.cases as BackendData['witnessCases'],
  }
}
