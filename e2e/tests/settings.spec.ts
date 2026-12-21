import { expect, test } from '@playwright/test'

import { askCannedQuestion, createSampleConnection, openConnection } from './helpers'

// The canned answer has three rows, one per product type.
const LIMIT = 2

test('an admin sets the row limit, the next query is cut at it, and Reset brings it back', async ({
  page,
  request,
}, testInfo) => {
  const { name: connectionName } = await createSampleConnection(request, testInfo)
  const limits = page.getByRole('form', { name: 'Query limits' })
  const rowLimit = limits.getByRole('spinbutton', { name: 'Row limit' })

  try {
    await page.goto('/settings')
    await rowLimit.fill(String(LIMIT))
    await limits.getByRole('button', { name: 'Save' }).click()
    await expect(limits.getByRole('status', { name: 'Save: Query limits' })).toContainText('Saved.')
    await expect(rowLimit).toHaveValue(String(LIMIT))
    await expect(limits.getByLabel('Row limit source: Saved here')).toBeVisible()

    await openConnection(page, connectionName)
    await askCannedQuestion(page)
    await expect(page.getByText(`Only the first ${LIMIT} rows are shown`).first()).toBeVisible()

    await page.goto('/settings')
    await limits.getByRole('button', { name: 'Reset Row limit' }).click()
    await expect(limits.getByRole('status', { name: 'Reset: Query limits' })).toBeVisible()
    await expect(limits.getByLabel(/Row limit source: (From \.env|Default)/)).toBeVisible()
    await expect(rowLimit).not.toHaveValue(String(LIMIT))
  } finally {
    // Never leave the limit behind for later runs, even when a step above failed.
    await request.delete('/api/admin/settings/query.row_limit')
  }

  await openConnection(page, connectionName)
  await askCannedQuestion(page)
  await expect(page.getByText(/Only the first \d+ rows are shown/)).toHaveCount(0)
})
