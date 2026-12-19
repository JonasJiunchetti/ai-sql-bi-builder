import { expect, test } from '@playwright/test'

import {
  askCannedQuestion,
  CHART_TITLE,
  createSampleConnection,
  openConnection,
  uniqueName,
} from './helpers'

test('save an answer to a new dashboard and see it rerun', async ({ page, request }, testInfo) => {
  const { name: connectionName } = await createSampleConnection(request, testInfo)
  const dashboardName = uniqueName('E2E dashboard', testInfo)
  await openConnection(page, connectionName)
  await askCannedQuestion(page)

  await page.getByRole('button', { name: 'Save to dashboard' }).click()
  const dialog = page.getByRole('dialog', { name: 'Save to dashboard' })
  await expect(dialog.getByLabel('Title')).toHaveValue(CHART_TITLE)
  await dialog.getByLabel('Dashboard', { exact: true }).selectOption({ label: 'New dashboard…' })
  await dialog.getByLabel('New dashboard name').fill(dashboardName)
  await dialog.getByRole('button', { name: 'Save', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: 'Saved to' })).toContainText(dashboardName)

  await page.getByRole('link', { name: 'Dashboards', exact: true }).click()
  const entry = page.getByRole('listitem').filter({ has: page.getByRole('link', { name: dashboardName, exact: true }) })
  await expect(entry).toContainText('1 chart')
  await entry.getByRole('link', { name: dashboardName, exact: true }).click()

  await expect(page.getByRole('heading', { level: 1, name: dashboardName })).toBeVisible()
  const tile = page.getByRole('article', { name: CHART_TITLE })
  await expect(tile).toBeVisible()
  await tile.getByRole('button', { name: 'Table', exact: true }).click()
  const table = tile.getByRole('table', { name: 'Query result' })
  await expect(table.getByRole('row')).toHaveCount(4)
  await expect(table).toContainText('cosmetics')
  await expect(table).toContainText('skincare')
})
