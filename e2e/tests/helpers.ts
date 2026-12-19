import { expect, type APIRequestContext, type Page, type TestInfo } from '@playwright/test'

export const QUESTION = 'What is the total revenue by product type?'
export const CHART_TITLE = 'Total revenue by product type'
export const EXPECTED_SQL =
  'SELECT product_type, SUM(revenue_generated) AS total_revenue FROM supply_chain_products GROUP BY product_type ORDER BY product_type'

/** A name that no other test, worker or earlier run shares. */
export function uniqueName(prefix: string, testInfo: TestInfo): string {
  return `${prefix} ${Date.now()}-${testInfo.workerIndex}-${testInfo.parallelIndex}-${Math.floor(Math.random() * 1e6)}`
}

export function samplePassword(): string {
  const password = process.env.SAMPLEDB_READER_PASSWORD
  if (!password) throw new Error('SAMPLEDB_READER_PASSWORD is not set in the e2e service')
  return password
}

/**
 * Creates a connection to the bundled sample database, marked as sample data, through /api.
 * It does not use POST /connections/sample: that route allows one bundled sample per
 * database, so parallel specs (and journey 1) would collide on it.
 */
export async function createSampleConnection(
  request: APIRequestContext,
  testInfo: TestInfo,
): Promise<{ id: number; name: string }> {
  const name = uniqueName('E2E sample', testInfo)
  const response = await request.post('/api/connections', {
    data: {
      name,
      host: 'sampledb',
      port: 5432,
      database: 'sampledb',
      username: 'sample_reader',
      password: samplePassword(),
      tls_mode: 'disable',
      is_sample: true,
    },
  })
  expect(response.ok(), await response.text()).toBe(true)
  const { id } = (await response.json()) as { id: number }
  return { id, name }
}

/** Opens the connection page from the Connections list, as a user would. */
export async function openConnection(page: Page, name: string): Promise<void> {
  await page.goto('/connections')
  await page.getByRole('link', { name, exact: true }).click()
  await expect(page.getByRole('heading', { level: 1, name })).toBeVisible()
}

/** Asks the canned question and waits for the answer to show. */
export async function askCannedQuestion(page: Page): Promise<void> {
  await page.getByLabel('Ask a question').fill(QUESTION)
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await expect(page.getByRole('region', { name: 'Answer' })).toBeVisible()
}
