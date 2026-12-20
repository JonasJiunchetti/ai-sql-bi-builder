import { expect, test } from '@playwright/test'

import {
  askCannedQuestion,
  createSampleConnection,
  openConnection,
  signInThroughPage,
  SIGNED_OUT,
  uniqueName,
} from './helpers'

test('an admin adds a builder, who builds a dashboard; deleting the builder hands it over', async ({
  page,
  request,
  browser,
}, testInfo) => {
  const tag = uniqueName('e2e', testInfo).replace(/\W+/g, '-').toLowerCase()
  const builder = { name: `Builder ${tag}`, email: `builder-${tag}@example.test` }
  const temporary = 'temporary password 1'
  const own = 'the builder own password'
  const dashboardName = uniqueName('E2E handed over', testInfo)
  const { name: connectionName } = await createSampleConnection(request, testInfo)

  // The admin adds the builder.
  await page.goto('/users')
  await page.getByRole('button', { name: 'Add user' }).click()
  const add = page.getByRole('form', { name: 'Add user' })
  await add.getByLabel('Name').fill(builder.name)
  await add.getByLabel('Email').fill(builder.email)
  await add.getByLabel('Role').selectOption('builder')
  await add.getByLabel('Temporary password').fill(temporary)
  await add.getByRole('button', { name: 'Add user' }).click()
  const row = page.getByRole('row').filter({ hasText: builder.email })
  await expect(row).toContainText('Temporary password')

  // The builder signs in, must choose a new password, then saves an answer to a dashboard.
  const builderContext = await browser.newContext({ storageState: SIGNED_OUT })
  const builderPage = await builderContext.newPage()
  await builderPage.goto('/dashboards')
  await signInThroughPage(builderPage, { email: builder.email, password: temporary })
  await expect(builderPage.getByRole('heading', { level: 1, name: 'Choose a new password' })).toBeVisible()
  await builderPage.getByLabel('Temporary password').fill(temporary)
  await builderPage.getByLabel('New password', { exact: true }).fill(own)
  await builderPage.getByLabel('New password again').fill(own)
  await builderPage.getByRole('button', { name: 'Save new password' }).click()
  await expect(builderPage.getByRole('heading', { level: 1, name: 'Dashboards' })).toBeVisible()

  await openConnection(builderPage, connectionName)
  await askCannedQuestion(builderPage)
  await builderPage.getByRole('button', { name: 'Save to dashboard' }).click()
  const save = builderPage.getByRole('dialog', { name: 'Save to dashboard' })
  await save.getByLabel('Dashboard', { exact: true }).selectOption({ label: 'New dashboard…' })
  await save.getByLabel('New dashboard name').fill(dashboardName)
  await save.getByRole('button', { name: 'Save', exact: true }).click()
  await expect(builderPage.getByRole('status').filter({ hasText: 'Saved to' })).toContainText(dashboardName)

  // The admin deletes the builder and takes the dashboard.
  await page.reload()
  await expect(row.getByRole('cell').nth(3)).toHaveText('1')
  await row.getByRole('button', { name: `Delete ${builder.name}` }).click()
  const remove = page.getByRole('form', { name: 'Delete user' })
  await expect(remove.getByRole('list', { name: `Dashboards of ${builder.name}` })).toContainText(dashboardName)
  await expect(remove.getByRole('button', { name: 'Delete user' })).toBeDisabled()
  const admin = (await (await request.get('/api/auth/me')).json()) as { id: number }
  await remove.getByLabel('Give their dashboards to').selectOption(String(admin.id))
  await remove.getByRole('button', { name: 'Delete user' }).click()
  await expect(page.getByRole('row').filter({ hasText: builder.email })).toHaveCount(0)

  // The builder's session is gone; the dashboard now belongs to the admin.
  expect((await builderPage.request.get('/api/auth/me')).status()).toBe(401)
  await page.goto('/dashboards')
  await expect(page.getByRole('link', { name: dashboardName, exact: true })).toBeVisible()
  const dashboards = (await (await request.get('/api/dashboards')).json()) as {
    dashboards: { name: string; owner_name: string }[]
  }
  expect(dashboards.dashboards.find((d) => d.name === dashboardName)?.owner_name).toBe('E2E admin')
  await builderContext.close()
})
