import { expect, request as newRequest, test } from '@playwright/test'

import { createSampleConnection, signInThroughApi, SIGNED_OUT, uniqueName } from './helpers'

const TEMPORARY = 'temporary password 1'

test('a builder shares a dashboard with one viewer; another viewer cannot see it', async ({
  request,
  browser,
  baseURL,
}, testInfo) => {
  // The admin (this test's request context) adds a builder and two viewers through /api.
  const tag = uniqueName('e2e', testInfo).replace(/\W+/g, '-').toLowerCase()
  const dashboardName = uniqueName('E2E shared', testInfo)
  const { id: connectionId } = await createSampleConnection(request, testInfo)
  const people = {
    builder: { name: `Builder ${tag}`, email: `share-builder-${tag}@example.test`, role: 'builder' },
    vera: { name: `Vera ${tag}`, email: `share-vera-${tag}@example.test`, role: 'viewer' },
    victor: { name: `Victor ${tag}`, email: `share-victor-${tag}@example.test`, role: 'viewer' },
  }
  const own = (key: string) => `the own password of ${key}`
  for (const [key, person] of Object.entries(people)) {
    const added = await request.post('/api/users', { data: { ...person, temporary_password: TEMPORARY } })
    expect(added.ok(), await added.text()).toBe(true)
    // Each chooses their own password, so their browser opens on the app.
    const api = await newRequest.newContext({ baseURL, storageState: SIGNED_OUT })
    await signInThroughApi(api, { email: person.email, password: TEMPORARY })
    const changed = await api.post('/api/auth/password', {
      data: { current_password: TEMPORARY, new_password: own(key) },
    })
    expect(changed.ok(), await changed.text()).toBe(true)
    await api.dispose()
  }

  async function signedIn(key: keyof typeof people) {
    const context = await browser.newContext({ storageState: SIGNED_OUT })
    await signInThroughApi(context.request, { email: people[key].email, password: own(key) })
    return { context, page: await context.newPage() }
  }

  // The builder makes a dashboard, then shares it with Vera from the Share dialog.
  const builder = await signedIn('builder')
  const created = await builder.context.request.post('/api/dashboards', {
    data: { name: dashboardName, connection_id: connectionId },
  })
  expect(created.ok(), await created.text()).toBe(true)
  const { id: dashboardId } = (await created.json()) as { id: number }
  await builder.page.goto(`/dashboards/${dashboardId}`)
  await builder.page.getByRole('button', { name: 'Share', exact: true }).click()
  const form = builder.page.getByRole('form', { name: 'Share' })
  await expect(form.getByRole('switch')).not.toBeChecked()
  await form.getByLabel('Find people').fill(tag)
  await expect(form.getByRole('checkbox', { name: people.builder.name })).toHaveCount(0)
  await form.getByRole('checkbox', { name: people.vera.name }).check()
  await form.getByRole('button', { name: 'Save' }).click()
  await expect(form).toBeHidden()

  // Vera sees it, marked as shared with her; Victor neither sees it nor opens its URL.
  const vera = await signedIn('vera')
  await vera.page.goto('/dashboards')
  const row = vera.page.getByRole('listitem').filter({ hasText: dashboardName })
  await expect(row).toContainText('Shared with you')
  await expect(row).toContainText(`By ${people.builder.name}`)
  await row.getByRole('link', { name: dashboardName }).click()
  await expect(vera.page.getByRole('heading', { level: 1, name: dashboardName })).toBeVisible()
  await expect(vera.page.getByRole('button', { name: 'Share', exact: true })).toHaveCount(0)

  const victor = await signedIn('victor')
  await victor.page.goto('/dashboards')
  await expect(victor.page.getByRole('heading', { level: 1, name: 'Dashboards' })).toBeVisible()
  await expect(victor.page.getByRole('link', { name: dashboardName })).toHaveCount(0)
  await victor.page.goto(`/dashboards/${dashboardId}`)
  await expect(victor.page.getByText('This dashboard does not exist.')).toBeVisible()

  for (const opened of [builder, vera, victor]) await opened.context.close()
})
