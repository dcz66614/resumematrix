// Playwright evidence for T007: real screenshots + a real keyboard-operation
// log against the production build (vite preview serves dist/).
import { test, expect } from '@playwright/test'
import * as fs from 'node:fs'
import * as path from 'node:path'
import { fileURLToPath } from 'node:url'

// ESM-safe directory: package.json has "type": "module", so __dirname does
// not exist here (T008 fix for the T007 defect: bare `npx playwright test`
// failed with `ReferenceError: __dirname is not defined in ES module scope`).
const __dirname = path.dirname(fileURLToPath(import.meta.url))

const EVIDENCE_DIR =
  process.env.T007_EVIDENCE_DIR ?? path.resolve(__dirname, 'screenshots')

test.beforeAll(() => {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true })
})

async function selectCase(page: import('@playwright/test').Page, caseId: string) {
  await page.getByLabel('Select case').selectOption(caseId)
  await expect(page.getByRole('heading', { name: new RegExp(caseId) })).toBeVisible()
}

test('graph-compare screenshots: COMPATIBLE, MIGRATION_REQUIRED, INCOMPATIBLE', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByLabel('Select case')).toBeVisible()
  await page.screenshot({ path: path.join(EVIDENCE_DIR, '01-compatible-m01.png'), fullPage: true })

  await selectCase(page, 'CASE-CP-G01-P01-M02')
  await expect(page.getByText('MIGRATION_REQUIRED', { exact: true })).toBeVisible()
  await page.screenshot({ path: path.join(EVIDENCE_DIR, '02-migration-required-m02.png'), fullPage: true })

  await selectCase(page, 'CASE-CP-G01-P01-M03')
  await expect(page.getByText('INCOMPATIBLE', { exact: true })).toBeVisible()
  await expect(page.getByText(/Empty — resume is blocked/)).toBeVisible()
  await page.screenshot({ path: path.join(EVIDENCE_DIR, '03-incompatible-m03.png'), fullPage: true })
})

test('keyboard operation log: focus, ArrowDown, Enter, cross-panel sync', async ({ page }) => {
  const log: { step: number; action: string; observed: string }[] = []
  await page.goto('/')
  await expect(page.getByLabel('Select case')).toBeVisible()
  await selectCase(page, 'CASE-CP-G01-P01-M02')

  const oldPrepare = page.locator('section[aria-label="Old version graph (v1.0.0)"] [data-node-id="prepare"]')
  await oldPrepare.focus()
  log.push({ step: 1, action: 'focus old-panel node prepare', observed: await page.evaluate(() => document.activeElement?.getAttribute('data-node-id') ?? 'none') })

  await page.keyboard.press('ArrowDown')
  log.push({ step: 2, action: 'press ArrowDown', observed: await page.evaluate(() => document.activeElement?.getAttribute('data-node-id') ?? 'none') })
  expect(await page.evaluate(() => document.activeElement?.getAttribute('data-node-id'))).toBe('tool.lookup')

  await page.keyboard.press('Enter')
  await expect(page.getByTestId('selection-status')).toContainText('semantic key “lookup”')
  log.push({ step: 3, action: 'press Enter on tool.lookup', observed: (await page.getByTestId('selection-status').textContent()) ?? '' })

  // Cross-panel sync: the same semantic key is selected in the new panel.
  const newSelected = page.locator(
    'section[aria-label="New version graph (v1.1.0)"] [data-node-id="tool.lookup"]',
  )
  const outline = await newSelected.evaluate((el) => (el as SVGElement).style.outline)
  log.push({ step: 4, action: 'check new-panel tool.lookup selection outline', observed: outline || '(none — check aria)' })
  const aria = await newSelected.getAttribute('aria-label')
  log.push({ step: 5, action: 'check new-panel tool.lookup aria-label', observed: aria ?? '' })
  expect(aria).toContain('Selected.')

  await page.screenshot({ path: path.join(EVIDENCE_DIR, '04-keyboard-selected-lookup.png'), fullPage: true })
  fs.writeFileSync(
    path.join(EVIDENCE_DIR, 'keyboard-operations.json'),
    JSON.stringify({ case: 'CASE-CP-G01-P01-M02', steps: log }, null, 2),
  )
})
