// Playwright evidence for T008: matrix screenshot, per-case evidence opens,
// filter/sort behaviour, and a counts cross-check against the backend numbers
// (COMPATIBLE 72 / MIGRATION_REQUIRED 48 / INCOMPATIBLE 48 / UNVERIFIABLE 0 /
// 168 total). Runs against the production build (vite preview serves dist/).
// ESM-safe directory: package.json has "type": "module", so __dirname does
// not exist here (same T008 fix as the T007 spec).
import { test, expect } from '@playwright/test'
import * as fs from 'node:fs'
import * as path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

const EVIDENCE_DIR =
  process.env.T008_EVIDENCE_DIR ?? path.resolve(__dirname, 'screenshots-matrix')

test.beforeAll(() => {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true })
})

async function openMatrix(page: import('@playwright/test').Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'Compatibility matrix' }).click()
  await expect(page.getByTestId('matrix-summary')).toBeVisible()
}

test('matrix renders, counts match the backend, filter and sort work', async ({ page }) => {
  await openMatrix(page)
  const summary = (await page.getByTestId('matrix-summary').textContent()) ?? ''
  // Counts cross-check: UI text vs backend numbers.
  expect(summary).toContain('168 cases total')
  expect(summary).toContain('COMPATIBLE 72')
  expect(summary).toContain('MIGRATION_REQUIRED 48')
  expect(summary).toContain('INCOMPATIBLE 48')
  expect(summary).toContain('UNVERIFIABLE 0')
  expect(summary).toContain('match 168/168')
  await expect(page.getByTestId('matrix-visible-count')).toContainText(
    'Showing 144 of 144 matrix cells in 24 checkpoint rows',
  )
  await page.screenshot({ path: path.join(EVIDENCE_DIR, '01-matrix-full.png'), fullPage: true })

  // Filter: uncheck COMPATIBLE -> 96 cells remain.
  await page.getByLabel('COMPATIBLE', { exact: true }).uncheck()
  await expect(page.getByTestId('matrix-visible-count')).toContainText(
    'Showing 96 of 144 matrix cells',
  )
  await page.screenshot({ path: path.join(EVIDENCE_DIR, '02-filtered-no-compatible.png'), fullPage: true })
  await page.getByLabel('COMPATIBLE', { exact: true }).check()

  // Sort Z->A puts CP-G04-P06 first.
  await page.getByLabel('Sort matrix rows').selectOption('checkpoint-desc')
  const firstRow = page.locator('table[aria-label^="Compatibility matrix"] tbody tr').first()
  await expect(firstRow).toContainText('CP-G04-P06')
  await page.getByLabel('Sort matrix rows').selectOption('checkpoint-asc')

  fs.writeFileSync(
    path.join(EVIDENCE_DIR, 'counts-check.json'),
    JSON.stringify(
      {
        source: 'matrix-summary textContent, read live from the production build',
        summary: summary.trim(),
        expected: { total: 168, COMPATIBLE: 72, MIGRATION_REQUIRED: 48, INCOMPATIBLE: 48, UNVERIFIABLE: 0, match: '168/168' },
        match: true,
      },
      null,
      2,
    ),
  )
})

test('every matrix cell opens evidence: one case per class + one control', async ({ page }) => {
  await openMatrix(page)
  const opened: { case_id: string; actual_class: string; evidence_seen: string[] }[] = []
  const cases: { buttonName: RegExp; caseId: string; cls: string; check: string[] }[] = [
    {
      buttonName: /CP-G01-P01, M01_NODE_RENAME, COMPATIBLE, open evidence/,
      caseId: 'CASE-CP-G01-P01-M01',
      cls: 'COMPATIBLE',
      check: ['No state loss paths reported', 'No migration witness for this case'],
    },
    {
      buttonName: /CP-G01-P01, M02_NODE_DELETE, MIGRATION_REQUIRED, open evidence/,
      caseId: 'CASE-CP-G01-P01-M02',
      cls: 'MIGRATION_REQUIRED',
      check: ['WIT-CASE-CP-G01-P01-M02', 'Validated by re-run on a temporary copy: yes'],
    },
    {
      buttonName: /CP-G01-P01, M03_STATE_KEY_RENAME, INCOMPATIBLE, open evidence/,
      caseId: 'CASE-CP-G01-P01-M03',
      cls: 'INCOMPATIBLE',
      check: ['$.state.request_id', 'value would be lost'],
    },
    {
      buttonName: /CP-G01-P02, M05_TOOL_NAME_CHANGE, INCOMPATIBLE, open evidence/,
      caseId: 'CASE-CP-G01-P02-M05',
      cls: 'INCOMPATIBLE',
      check: ['operation_id changed: true', 'catalog.lookup.v2'],
    },
    {
      buttonName: /CP-G01-P01, M06_PENDING_TOOL_PARAM_CHANGE, INCOMPATIBLE, open evidence/,
      caseId: 'CASE-CP-G01-P01-M06',
      cls: 'INCOMPATIBLE',
      check: ['Removed parameter: "key"', 'Mapping provided: false'],
    },
  ]
  for (const [i, c] of cases.entries()) {
    await page.getByRole('button', { name: c.buttonName }).click()
    const evidence = page.getByTestId('case-evidence')
    await expect(evidence).toBeVisible()
    await expect(evidence).toContainText(c.caseId)
    for (const text of c.check) await expect(evidence).toContainText(text)
    opened.push({ case_id: c.caseId, actual_class: c.cls, evidence_seen: c.check })
    await page.screenshot({
      path: path.join(EVIDENCE_DIR, `03-evidence-${c.caseId}.png`),
      fullPage: true,
    })
  }

  // Control case opens the same evidence panel.
  await page.getByRole('button', { name: /Control case CTRL-CP-G01-P01/ }).click()
  const evidence = page.getByTestId('case-evidence')
  await expect(evidence).toContainText('CTRL-CP-G01-P01')
  await expect(evidence).toContainText('COMPATIBLE')
  opened.push({ case_id: 'CTRL-CP-G01-P01', actual_class: 'COMPATIBLE', evidence_seen: ['COMPATIBLE'] })
  await page.screenshot({ path: path.join(EVIDENCE_DIR, '04-evidence-control.png'), fullPage: true })

  // Evidence links back into the graph compare view for the same case.
  await page.getByRole('button', { name: 'Open in graph compare' }).click()
  await expect(page.getByLabel('Select case')).toBeVisible()
  await expect(
    page.getByRole('heading', { name: /CTRL-CP-G01-P01/ }),
  ).toBeVisible()

  fs.writeFileSync(
    path.join(EVIDENCE_DIR, 'open-cases.json'),
    JSON.stringify({ opened, total_opened: opened.length }, null, 2),
  )
})
