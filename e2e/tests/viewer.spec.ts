import { expect, test } from '@playwright/test'

import { createSampleConnection, signInThroughPage, SIGNED_OUT, uniqueName } from './helpers'

test('a viewer opens a dashboard shared with them, sets a date range and sees no edit controls', async ({
  request,
  browser,
}, testInfo) => {
  // The admin (this test's request context) prepares a dashboard and a viewer through /api.
  const tag = uniqueName('e2e', testInfo).replace(/\W+/g, '-').toLowerCase()
  const viewer = { name: `Viewer ${tag}`, email: `viewer-${tag}@example.test` }
  const temporary = 'temporary password 1'
  const own = 'the viewer own password'
  const dashboardName = uniqueName('E2E viewer', testInfo)
  const { id: connectionId } = await createSampleConnection(request, testInfo)
  const created = await request.post('/api/dashboards', {
    data: { name: dashboardName, connection_id: connectionId },
  })
  expect(created.ok(), await created.text()).toBe(true)
  const { id: dashboardId } = (await created.json()) as { id: number }
  const chart = await request.post(`/api/dashboards/${dashboardId}/charts`, {
    data: {
      title: 'Orders',
      sql: 'SELECT count(*) AS orders FROM supply_chain_products',
      chart_spec: null,
      date_column: { schema: 'public', table: 'supply_chain_products', column: 'order_date' },
    },
  })
  expect(chart.ok(), await chart.text()).toBe(true)
  const user = await request.post('/api/users', {
    data: { name: viewer.name, email: viewer.email, role: 'viewer', temporary_password: temporary },
  })
  expect(user.ok(), await user.text()).toBe(true)
  const { id: viewerId } = (await user.json()) as { id: number }
  const shared = await request.put(`/api/dashboards/${dashboardId}/shares`, {
    data: { everyone: false, user_ids: [viewerId] },
  })
  expect(shared.ok(), await shared.text()).toBe(true)

  // The viewer signs in and chooses their own password.
  const context = await browser.newContext({ storageState: SIGNED_OUT })
  const page = await context.newPage()
  await page.goto('/dashboards')
  await signInThroughPage(page, { email: viewer.email, password: temporary })
  await page.getByLabel('Temporary password').fill(temporary)
  await page.getByLabel('New password', { exact: true }).fill(own)
  await page.getByLabel('New password again').fill(own)
  await page.getByRole('button', { name: 'Save new password' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Dashboards' })).toBeVisible()

  // Only Dashboards in the navigation.
  const nav = page.getByRole('navigation')
  await expect(nav.getByRole('link')).toHaveText(['Dashboards'])

  // The dashboard opens and its tile runs.
  await page.getByRole('link', { name: dashboardName, exact: true }).click()
  await expect(page.getByRole('heading', { level: 1, name: dashboardName })).toBeVisible()
  const tile = page.getByRole('article', { name: 'Orders' })
  await expect(tile.getByRole('table')).toBeVisible()

  // A date range reruns the tile with the filter.
  await page.getByRole('button', { name: /^Date range/ }).click()
  const days = page.getByRole('grid').first().getByRole('gridcell')
  await days.getByRole('button', { name: /\b1st\b/ }).first().click()
  await days.getByRole('button', { name: /\b20th\b/ }).first().click()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: /^Date range: \d{4}-\d{2}-01 to \d{4}-\d{2}-20$/ })).toBeVisible()
  await expect(page).toHaveURL(/from=\d{4}-\d{2}-01&to=\d{4}-\d{2}-20/)
  await tile.getByRole('button', { name: 'SQL' }).click()
  await expect(tile.locator('pre')).toContainText('order_date')
  await tile.getByRole('button', { name: 'Table' }).click()
  await expect(tile.getByRole('table')).toBeVisible()

  // No edit, save or delete controls.
  await expect(page.getByRole('button', { name: 'Refresh' })).toBeVisible()
  for (const name of [/Edit layout/, /Rename/, /^Delete/, /^Remove/, /^Date column of/]) {
    await expect(page.getByRole('button', { name })).toHaveCount(0)
  }

  // Presenting fills the screen without those controls; the range stays and no tile runs again.
  let runs = 0
  page.on('request', (request) => {
    if (/\/charts\/\d+\/run$/.test(request.url())) runs += 1
  })
  const url = page.url()
  await page.getByRole('button', { name: 'Present', exact: true }).click()
  await expect.poll(() => page.evaluate(() => document.fullscreenElement !== null)).toBe(true)
  await expect(page.getByRole('navigation')).toHaveCount(0)
  await expect(tile.getByRole('table')).toBeVisible()
  await expect(tile.getByRole('button', { name: 'SQL' })).toHaveCount(0)
  // Every rendered control; the header is display: none, so the keyboard cannot reach it. The
  // table's own column buttons only sort it.
  const controls = page.locator(':is(a[href], button, input, select, [tabindex="0"]):visible')
  await expect(controls.and(page.locator(':not(table *)'))).toHaveText([/ to /, 'Clear', 'Refresh', 'Exit'])
  await page.keyboard.press('Escape')
  await expect(page.getByRole('navigation', { name: 'Main' })).toBeVisible()
  await expect.poll(() => page.evaluate(() => document.fullscreenElement === null)).toBe(true)
  expect(page.url()).toBe(url)
  expect(runs).toBe(0)

  // A connection page is not for viewers, and the API refuses SQL.
  await page.goto(`/connections/${connectionId}`)
  await expect(page.getByRole('alert')).toContainText('Your role (viewer) cannot open this page.')
  const query = await page.request.post(`/api/connections/${connectionId}/query`, {
    data: { sql: 'SELECT 1' },
  })
  expect(query.status()).toBe(403)
  await context.close()
})
