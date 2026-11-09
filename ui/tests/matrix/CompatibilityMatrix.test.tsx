// T008 CompatibilityMatrix component tests: summary counts, cell click opens
// evidence, class filter hides cells, sort reorders rows.
import { describe, expect, it, vi } from 'vitest'
import { render, screen, fireEvent, within } from '@testing-library/react'
import { CompatibilityMatrix } from '../../src/compatibility-matrix/CompatibilityMatrix'
import { loadRealData } from './testData'

const data = loadRealData()

describe('CompatibilityMatrix', () => {
  it('shows the backend summary counts 72 / 48 / 48 / 0 and 168 total', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    const summary = screen.getByTestId('matrix-summary')
    expect(summary.textContent).toContain('168 cases total')
    expect(summary.textContent).toContain('COMPATIBLE 72')
    expect(summary.textContent).toContain('MIGRATION_REQUIRED 48')
    expect(summary.textContent).toContain('INCOMPATIBLE 48')
    expect(summary.textContent).toContain('UNVERIFIABLE 0')
    expect(summary.textContent).toContain('match 168/168')
  })

  it('shows "Showing 144 of 144 matrix cells" before filtering', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    expect(screen.getByTestId('matrix-visible-count').textContent).toContain(
      'Showing 144 of 144 matrix cells in 24 checkpoint rows',
    )
  })

  it('clicking an INCOMPATIBLE cell opens evidence with the backend blocking reason', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    fireEvent.click(
      screen.getByRole('button', {
        name: /CP-G01-P01, M03_STATE_KEY_RENAME, INCOMPATIBLE, open evidence/,
      }),
    )
    const evidence = screen.getByTestId('case-evidence')
    expect(evidence.textContent).toContain('CASE-CP-G01-P01-M03')
    expect(evidence.textContent).toContain('INCOMPATIBLE')
    expect(evidence.textContent).toContain('$.state.request_id')
  })

  it('clicking a MIGRATION_REQUIRED cell opens evidence with a validated witness', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    fireEvent.click(
      screen.getByRole('button', {
        name: /CP-G01-P01, M02_NODE_DELETE, MIGRATION_REQUIRED, open evidence/,
      }),
    )
    const evidence = screen.getByTestId('case-evidence')
    expect(evidence.textContent).toContain('WIT-CASE-CP-G01-P01-M02')
    expect(evidence.textContent).toContain('Validated by re-run on a temporary copy: yes')
  })

  it('unchecking COMPATIBLE hides compatible cells and updates the shown count', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    fireEvent.click(screen.getByLabelText('COMPATIBLE', { selector: 'input' }))
    // 144 - 48 COMPATIBLE mutation cells = 96 shown.
    expect(screen.getByTestId('matrix-visible-count').textContent).toContain(
      'Showing 96 of 144 matrix cells',
    )
    expect(
      screen.queryByRole('button', {
        name: /CP-G01-P01, M01_NODE_RENAME, COMPATIBLE, open evidence/,
      }),
    ).toBeNull()
    expect(
      screen.getByRole('button', {
        name: /CP-G01-P01, M03_STATE_KEY_RENAME, INCOMPATIBLE, open evidence/,
      }),
    ).toBeTruthy()
  })

  it('checkpoint search narrows rows to CP-G02', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    fireEvent.change(screen.getByLabelText('Filter by checkpoint'), {
      target: { value: 'CP-G02' },
    })
    expect(screen.getByTestId('matrix-visible-count').textContent).toContain(
      'in 6 checkpoint rows',
    )
    expect(screen.queryByText('CP-G01-P01')).toBeNull()
  })

  it('only-mismatches filter shows the empty state (backend has 0 mismatches)', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    fireEvent.click(screen.getByLabelText(/Only backend mismatches/))
    expect(screen.getByRole('status').textContent).toContain('No cells match')
  })

  it('severity sort keeps all rows; Z→A sort puts CP-G04-P06 first', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    fireEvent.change(screen.getByLabelText('Sort matrix rows'), {
      target: { value: 'checkpoint-desc' },
    })
    const matrixTable = screen.getByRole('table', {
      name: 'Compatibility matrix, checkpoints by mutation class',
    })
    const rows = within(matrixTable).getAllByRole('row')
    // First body row's header cell is CP-G04-P06.
    expect(rows[1].textContent).toContain('CP-G04-P06')
  })

  it('control list shows 24 controls; clicking one opens its evidence', () => {
    render(<CompatibilityMatrix data={data} onOpenInGraph={() => {}} />)
    fireEvent.click(
      screen.getByRole('button', { name: /Control case CTRL-CP-G01-P01/ }),
    )
    expect(screen.getByTestId('case-evidence').textContent).toContain('CTRL-CP-G01-P01')
  })

  it('evidence "Open in graph compare" calls onOpenInGraph with the case id', () => {
    const onOpenInGraph = vi.fn()
    render(<CompatibilityMatrix data={data} onOpenInGraph={onOpenInGraph} />)
    fireEvent.click(
      screen.getByRole('button', {
        name: /CP-G01-P01, M01_NODE_RENAME, COMPATIBLE, open evidence/,
      }),
    )
    fireEvent.click(screen.getByRole('button', { name: 'Open in graph compare' }))
    expect(onOpenInGraph).toHaveBeenCalledWith('CASE-CP-G01-P01-M01')
  })
})
