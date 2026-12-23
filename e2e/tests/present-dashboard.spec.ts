import { expect, test } from '@playwright/test'

import { createSampleConnection, uniqueName } from './helpers'

test('a dashboard is presented on the full screen, in a dark theme that survives a reload', async ({
  page,
  baseURL,
}, testInfo) => {
  const name = uniqueName('E2E present', testInfo)
  const { id: connectionId } = await createSampleConnection(page.request, testInfo)
  const created = await page.request.post('/api/dashboards', { data: { name, connection_id: connectionId } })
  expect(created.ok(), await created.text()).toBe(true)
  const { id } = (await created.json()) as { id: number }
  const chart = await page.request.post(`/api/dashboards/${id}/charts`, {
    data: {
      title: 'Revenue',
      sql: 'SELECT product_type, SUM(revenue_generated) AS total_revenue FROM supply_chain_products GROUP BY 1 ORDER BY 1',
      chart_spec: { type: 'bar', x: 'product_type', y: ['total_revenue'], series: null, title: 'Revenue' },
      date_column: null,
    },
  })
  expect(chart.ok(), await chart.text()).toBe(true)

  const elsewhere: string[] = []
  let runs = 0
  page.on('request', (request) => {
    const url = new URL(request.url())
    if (url.protocol.startsWith('http') && url.origin !== new URL(baseURL ?? '').origin) elsewhere.push(url.href)
    if (/\/charts\/\d+\/run$/.test(url.pathname)) runs += 1
  })

  await page.goto(`/dashboards/${id}`)
  await expect(page).toHaveTitle('Askboard')
  const tile = page.getByRole('article', { name: 'Revenue' })
  await expect(tile.locator('canvas')).toBeVisible()
  expect(await page.evaluate(() => document.fonts.check('1em "Inter Variable"'))).toBe(true)
  // Not always 1: the dev server's StrictMode mounts the page twice.
  const opened = runs

  // Dark applies at once, without running the chart again.
  await page.getByRole('button', { name: /^User menu/ }).click()
  await page.getByRole('button', { name: 'Dark', exact: true }).click()
  await page.keyboard.press('Escape')
  await expect(page.locator('html')).toHaveClass(/dark/)
  await expect(tile.locator('canvas')).toBeVisible()

  // Presenting hides everything an audience does not need.
  await page.getByRole('button', { name: 'Present', exact: true }).click()
  await expect.poll(() => page.evaluate(() => document.fullscreenElement !== null)).toBe(true)
  await expect(page.getByRole('heading', { level: 1, name })).toBeVisible()
  await expect(tile.locator('canvas')).toBeVisible()
  await expect(page.getByRole('navigation')).toHaveCount(0)
  await expect(page.getByRole('button')).toHaveText([/All dates/, 'Clear', 'Refresh', 'Exit'])

  await page.getByRole('button', { name: 'Exit' }).click()
  await expect.poll(() => page.evaluate(() => document.fullscreenElement === null)).toBe(true)
  await expect(page.getByRole('navigation', { name: 'Main' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Present', exact: true })).toBeFocused()
  expect(runs).toBe(opened)

  // The other pages, for the requests they make.
  for (const [path, heading] of [
    ['/dashboards', 'Dashboards'],
    ['/connections', 'Connections'],
    ['/users', 'Users'],
    ['/settings', 'Settings'],
  ] as const) {
    await page.goto(path)
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible()
  }

  // The choice is there before the first paint of the next visit, also on the sign-in page.
  await page.reload({ waitUntil: 'commit' })
  await expect(page.locator('html')).toHaveClass(/dark/)
  await page.context().clearCookies()
  await page.goto('/sign-in')
  await expect(page.getByRole('form', { name: 'Sign in' })).toBeVisible()
  await expect(page.locator('html')).toHaveClass(/dark/)
  expect(elsewhere).toEqual([])
})
