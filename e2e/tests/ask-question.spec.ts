import { expect, test } from '@playwright/test'

import { askCannedQuestion, createSampleConnection, EXPECTED_SQL, openConnection } from './helpers'

test('ask a question and see the SQL and the result', async ({ page, request }, testInfo) => {
  const { name } = await createSampleConnection(request, testInfo)
  await openConnection(page, name)

  await askCannedQuestion(page)

  // The UI shows the provider and model in the answer summary.
  await expect(page.getByRole('region', { name: 'Answer' })).toContainText('Written by Fake (fake).')
  await expect(page.getByLabel('SQL', { exact: true })).toHaveValue(EXPECTED_SQL)

  const table = page.getByRole('table', { name: 'Query result' })
  await expect(table).toBeVisible()
  await expect(page.getByText('3 rows')).toBeVisible()
  const rows = table.getByRole('row')
  await expect(rows).toHaveCount(4) // header + 3
  await expect(rows.nth(1)).toContainText(/cosmetics\s*3500\.75/)
  await expect(rows.nth(2)).toContainText(/haircare\s*8500\.75/)
  await expect(rows.nth(3)).toContainText(/skincare\s*20001(\.00?)?/)
})
