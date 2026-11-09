// T008 matrix conformance: the numbers the UI displays must equal the
// backend JSON. Cross-checks matrix counts against the matrix's own `counts`
// field, witness ids against WITNESS_MATRIX.json, and controls against the
// frozen expected labels.
import { describe, expect, it } from 'vitest'
import matrixJson from '../../public/data/COMPATIBILITY_MATRIX.json'
import witnessJson from '../../public/data/WITNESS_MATRIX.json'
import mutationsJson from '../../public/data/MIGRATION_MUTATIONS.json'
import type { MatrixCase, WitnessEntry } from '../../src/data/backend'
import { countByClass } from '../../src/compatibility-matrix/matrixModel'

const cases = matrixJson.cases as MatrixCase[]
const witnesses = witnessJson.cases as WitnessEntry[]

describe('matrix conformance (UI numbers vs backend JSON)', () => {
  it('UI counts equal the matrix counts field: 72 / 48 / 48 / 0, match 168', () => {
    const counts = countByClass(cases)
    expect(counts.COMPATIBLE).toBe(matrixJson.counts.COMPATIBLE)
    expect(counts.MIGRATION_REQUIRED).toBe(matrixJson.counts.MIGRATION_REQUIRED)
    expect(counts.INCOMPATIBLE).toBe(matrixJson.counts.INCOMPATIBLE)
    expect(counts.UNVERIFIABLE).toBe(matrixJson.counts.UNVERIFIABLE)
    expect(matrixJson.counts.match).toBe(168)
    expect(matrixJson.counts.mismatch).toBe(0)
  })

  it('every matrix witness_id has exactly one witness entry, validated and minimal', () => {
    const byId = new Map(witnesses.map((w) => [w.case_id, w]))
    const withWitness = cases.filter((c) => c.witness_id !== null)
    expect(withWitness).toHaveLength(48)
    const problems: string[] = []
    for (const c of withWitness) {
      const w = byId.get(c.case_id)
      if (!w) problems.push(`${c.case_id}: no witness entry`)
      else {
        if (w.witness?.witness_id !== c.witness_id) problems.push(`${c.case_id}: witness_id mismatch`)
        if (w.validated !== true) problems.push(`${c.case_id}: not validated`)
        if (w.minimal !== true) problems.push(`${c.case_id}: not minimal`)
        if (w.witness_matches_fixture !== true) problems.push(`${c.case_id}: witness differs from fixture`)
      }
    }
    expect(problems).toEqual([])
    expect(witnesses.filter((w) => w.witness !== null)).toHaveLength(48)
  })

  it('cases without a witness have no witness entry and vice versa', () => {
    const witnessIds = new Set(witnesses.filter((w) => w.witness !== null).map((w) => w.case_id))
    const matrixIds = new Set(cases.filter((c) => c.witness_id !== null).map((c) => c.case_id))
    expect([...witnessIds].sort()).toEqual([...matrixIds].sort())
  })

  it('witness matrix totals agree: 168 cases, label_match 168, generated 48', () => {
    expect(witnessJson.total_cases).toBe(168)
    expect(witnessJson.label_match).toBe(168)
    expect(witnessJson.generated_witnesses).toBe(48)
    expect(witnessJson.validated_witnesses).toBe(48)
    expect(witnessJson.minimal_witnesses).toBe(48)
  })

  it('control matrix cases match the frozen control fixtures (COMPATIBLE)', () => {
    const controls = mutationsJson.control_cases as { case_id: string; expected_class: string }[]
    expect(controls).toHaveLength(24)
    for (const ctrl of controls) {
      const matrixCase = cases.find((c) => c.case_id === ctrl.case_id)
      expect(matrixCase).toBeDefined()
      expect(matrixCase!.actual_class).toBe(ctrl.expected_class)
      expect(matrixCase!.mutation_class).toBe('CONTROL')
    }
  })

  it('state loss is reported for exactly 8 cases, all M03 INCOMPATIBLE', () => {
    const lossy = cases.filter((c) => c.state_loss_paths.length > 0)
    expect(lossy).toHaveLength(8)
    expect(lossy.every((c) => c.mutation_class === 'M03_STATE_KEY_RENAME')).toBe(true)
    expect(lossy.every((c) => c.actual_class === 'INCOMPATIBLE')).toBe(true)
  })
})
