// T008 CaseEvidence component tests: state differences, tool parameter
// differences and migration witnesses, all verbatim from backend JSON.
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { CaseEvidence } from '../../src/case-evidence/CaseEvidence'
import { loadRealData } from './testData'

const data = loadRealData()
const noop = () => {}

describe('CaseEvidence', () => {
  it('M03 INCOMPATIBLE: shows state loss path, old/new state key, blocking reason', () => {
    render(
      <CaseEvidence data={data} caseId="CASE-CP-G01-P01-M03" onOpenInGraph={noop} onClose={noop} />,
    )
    const el = screen.getByTestId('case-evidence')
    expect(el.textContent).toContain('$.state.request_id')
    expect(el.textContent).toContain('request_id')
    expect(el.textContent).toContain('request_id_v2')
    expect(el.textContent).toContain('Mapping provided: false')
    expect(el.textContent).toContain('value would be lost')
    expect(el.textContent).toContain('No migration witness for this case')
  })

  it('M04 MIGRATION_REQUIRED: shows field narrowing old/new type and value', () => {
    // Find a real M04 MIGRATION_REQUIRED case from the backend data.
    const c = data.matrixCases.find(
      (x) => x.mutation_class === 'M04_FIELD_TYPE_NARROWING' && x.actual_class === 'MIGRATION_REQUIRED',
    )!
    render(<CaseEvidence data={data} caseId={c.case_id} onOpenInGraph={noop} onClose={noop} />)
    const el = screen.getByTestId('case-evidence')
    expect(el.textContent).toContain('score')
    expect(el.textContent).toContain('integer')
    expect(el.textContent).toContain('WIT-' + c.case_id)
    expect(el.textContent).toContain('Validated by re-run on a temporary copy: yes')
    expect(el.textContent).toContain('minimal: yes')
  })

  it('M05 MIGRATION_REQUIRED: shows old/new tool name and operation_id', () => {
    const c = data.matrixCases.find(
      (x) => x.mutation_class === 'M05_TOOL_NAME_CHANGE' && x.actual_class === 'MIGRATION_REQUIRED',
    )!
    render(<CaseEvidence data={data} caseId={c.case_id} onOpenInGraph={noop} onClose={noop} />)
    const el = screen.getByTestId('case-evidence')
    expect(el.textContent).toContain('Old tool name: lookup')
    expect(el.textContent).toContain('New tool name: find_item')
    expect(el.textContent).toContain('catalog.lookup.v1')
    expect(el.textContent).toContain('operation_id changed: false')
  })

  it('M05 INCOMPATIBLE: operation_id change is shown as changed', () => {
    const c = data.matrixCases.find(
      (x) => x.mutation_class === 'M05_TOOL_NAME_CHANGE' && x.actual_class === 'INCOMPATIBLE',
    )!
    render(<CaseEvidence data={data} caseId={c.case_id} onOpenInGraph={noop} onClose={noop} />)
    const el = screen.getByTestId('case-evidence')
    expect(el.textContent).toContain('operation_id changed: true')
    expect(el.textContent).toContain('catalog.lookup.v2')
  })

  it('M06: shows removed / added / renamed tool parameters verbatim', () => {
    const removed = data.matrixCases.find(
      (x) => x.mutation_class === 'M06_PENDING_TOOL_PARAM_CHANGE' && x.actual_class === 'INCOMPATIBLE',
    )!
    render(<CaseEvidence data={data} caseId={removed.case_id} onOpenInGraph={noop} onClose={noop} />)
    let el = screen.getByTestId('case-evidence')
    expect(el.textContent).toContain('Removed parameter: "key"')
    expect(el.textContent).toContain('Mapping provided: false')
    expect(el.textContent).toContain('Pending action at pause')
  })

  it('M06 COMPATIBLE: added optional parameter with default is shown', () => {
    const added = data.matrixCases.find(
      (x) =>
        x.mutation_class === 'M06_PENDING_TOOL_PARAM_CHANGE' &&
        x.actual_class === 'COMPATIBLE' &&
        (data.mutationCases.find((m) => m.case_id === x.case_id)?.change as Record<string, unknown>)
          ?.added_parameter !== null &&
        (data.mutationCases.find((m) => m.case_id === x.case_id)?.change as Record<string, unknown>)
          ?.added_parameter !== undefined,
    )!
    render(<CaseEvidence data={data} caseId={added.case_id} onOpenInGraph={noop} onClose={noop} />)
    const el = screen.getByTestId('case-evidence')
    expect(el.textContent).toContain('limit')
    expect(el.textContent).toContain('Added parameter')
  })

  it('control case: no state loss, no witness, pending action shown verbatim', () => {
    render(
      <CaseEvidence data={data} caseId="CTRL-CP-G01-P01" onOpenInGraph={noop} onClose={noop} />,
    )
    const el = screen.getByTestId('case-evidence')
    expect(el.textContent).toContain('CTRL-CP-G01-P01')
    expect(el.textContent).toContain('COMPATIBLE')
    expect(el.textContent).toContain('No state loss paths reported')
    expect(el.textContent).toContain('No migration witness for this case')
  })

  it('unknown case id renders an alert, not a crash', () => {
    render(
      <CaseEvidence data={data} caseId="CASE-DOES-NOT-EXIST" onOpenInGraph={noop} onClose={noop} />,
    )
    expect(screen.getByRole('alert').textContent).toContain('not found')
  })

  it('Close button calls onClose; Open in graph compare calls onOpenInGraph', () => {
    const onClose = vi.fn()
    const onOpenInGraph = vi.fn()
    render(
      <CaseEvidence
        data={data}
        caseId="CASE-CP-G01-P01-M01"
        onOpenInGraph={onOpenInGraph}
        onClose={onClose}
      />,
    )
    screen.getByRole('button', { name: 'Close evidence' }).click()
    expect(onClose).toHaveBeenCalledTimes(1)
    screen.getByRole('button', { name: 'Open in graph compare' }).click()
    expect(onOpenInGraph).toHaveBeenCalledWith('CASE-CP-G01-P01-M01')
  })
})
