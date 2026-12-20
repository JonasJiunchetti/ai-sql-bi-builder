import { expect, type APIRequestContext, type Page, type TestInfo } from '@playwright/test'

/** The admin's signed-in browser state, written by auth.setup.ts and used by every journey. */
export const ADMIN_STATE = '.auth/admin.json'

/** A browser with no session, for journeys that sign in themselves. */
export const SIGNED_OUT = { cookies: [], origins: [] }

export interface Credentials {
  email: string
  password: string
}

/** The throwaway admin bin/dev e2e creates in this stack only. */
export function adminCredentials(): Credentials {
  const email = process.env.E2E_ADMIN_EMAIL
  const password = process.env.E2E_ADMIN_PASSWORD
  if (!email || !password) throw new Error('E2E_ADMIN_EMAIL and E2E_ADMIN_PASSWORD are not set; run bin/dev e2e')
  return { email, password }
}

/** Signs in through /api/auth/login; the request context keeps the session cookie. */
export async function signInThroughApi(request: APIRequestContext, { email, password }: Credentials): Promise<void> {
  const response = await request.post('/api/auth/login', { data: { email, password } })
  expect(response.ok(), await response.text()).toBe(true)
}

/** Signs in through the sign-in page, as a person would. */
export async function signInThroughPage(page: Page, { email, password }: Credentials): Promise<void> {
  const form = page.getByRole('form', { name: 'Sign in' })
  await form.getByLabel('Email').fill(email)
  await form.getByLabel('Password').fill(password)
  await form.getByRole('button', { name: 'Sign in' }).click()
}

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
