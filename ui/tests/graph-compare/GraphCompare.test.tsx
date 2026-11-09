import { describe, expect, it } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import matrixJson from '../../public/data/COMPATIBILITY_MATRIX.json'
import goldensJson from '../../public/data/CHECKPOINT_GOLDENS.json'
import mutationsJson from '../../public/data/MIGRATION_MUTATIONS.json'
import witnessJson from '../../public/data/WITNESS_MATRIX.json'
import { GraphCompare } from '../../src/graph-compare/GraphCompare'
import type { BackendData } from '../../src/data/backend'

const data: BackendData = {
  graphs: goldensJson.graphs as BackendData['graphs'],
  checkpoints: goldensJson.checkpoints as BackendData['checkpoints'],
  mutationCases: mutationsJson.mutation_cases as BackendData['mutationCases'],
  controlCases: mutationsJson.control_cases as BackendData['controlCases'],
  matrixCases: matrixJson.cases as BackendData['matrixCases'],
  witnessCases: witnessJson.cases as BackendData['witnessCases'],
}

describe('GraphCompare component', () => {
  it('renders pause position, backend classification, paths and text statuses for a COMPATIBLE case', () => {
    render(<GraphCompare data={data} caseId="CASE-CP-G01-P01-M01" />)
    expect(screen.getByText(/CASE-CP-G01-P01-M01/)).toBeTruthy()
    expect(screen.getByText('COMPATIBLE')).toBeTruthy()
    expect(screen.getByText(/BEFORE_NODE/)).toBeTruthy()
    // Status text appears in the SVG and again in the text node list.
    expect(screen.getAllByText(/Completed before pause/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Paused here/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Pending — on resume path/).length).toBeGreaterThan(0)
    // Both panels present
    expect(screen.getByLabelText('Old version graph (v1.0.0)')).toBeTruthy()
    expect(screen.getByLabelText('New version graph (v1.1.0)')).toBeTruthy()
    // Old resume path lists the paused node first (old and new lists both match)
    expect(screen.getAllByText(/prepare — pause position/).length).toBe(1)
  })

  it('renders first fork + blocking reason for an INCOMPATIBLE case, and empty new path', () => {
    render(<GraphCompare data={data} caseId="CASE-CP-G01-P01-M03" />)
    expect(screen.getByText('INCOMPATIBLE')).toBeTruthy()
    expect(screen.getByText(/request_id not present/)).toBeTruthy()
    expect(screen.getByText(/Empty — resume is blocked/)).toBeTruthy()
    expect(screen.getAllByText(/FIRST DIVERGENCE POINT/).length).toBeGreaterThan(0)
  })

  it('clicking a node in the old panel selects the same semantic node in the new panel', () => {
    const { container } = render(<GraphCompare data={data} caseId="CASE-CP-G01-P01-M02" />)
    expect(screen.getByText('MIGRATION_REQUIRED')).toBeTruthy()
    const oldNode = container.querySelector('[data-node-id="prepare"]')
    expect(oldNode).toBeTruthy()
    fireEvent.click(oldNode!)
    expect(screen.getByTestId('selection-status').textContent).toContain('semantic key “prepare”')
    // replacement node in the new panel carries the same semantic key
    expect(container.querySelector('[data-node-id="prepare.replacement"]')).toBeTruthy()
  })

  it('keyboard: ArrowDown moves focus along the resume path; Enter selects', () => {
    const { container } = render(<GraphCompare data={data} caseId="CASE-CP-G01-P01-M01" />)
    const first = container.querySelector('[data-node-id="prepare"]') as HTMLElement
    expect(first).toBeTruthy()
    first.focus()
    expect(document.activeElement).toBe(first)
    fireEvent.keyDown(first, { key: 'ArrowDown' })
    expect(document.activeElement?.getAttribute('data-node-id')).toBe('tool.lookup')
    fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'Enter' })
    expect(screen.getByTestId('selection-status').textContent).toContain('semantic key “lookup”')
  })

  it('unknown case renders an alert, not a crash', () => {
    render(<GraphCompare data={data} caseId="CASE-DOES-NOT-EXIST" />)
    expect(screen.getByRole('alert').textContent).toContain('not found')
  })
})
