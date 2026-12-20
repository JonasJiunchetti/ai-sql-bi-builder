import { expect, test } from '@playwright/test'

import { adminCredentials, SIGNED_OUT, signInThroughPage } from './helpers'

test.use({ storageState: SIGNED_OUT })

test('sign in, see the user menu, sign out', async ({ page }) => {
  const admin = adminCredentials()

  // Without a session every page leads to sign-in, and the api answers 401.
  await page.goto('/connections')
  await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible()
  expect((await page.request.get('/api/dashboards')).status()).toBe(401)

  await signInThroughPage(page, { email: admin.email, password: 'not the right password' })
  await expect(page.getByText('Wrong email or password.')).toBeVisible()

  // The email in other letter case still signs in, and the asked-for page opens.
  await signInThroughPage(page, { email: admin.email.toUpperCase(), password: admin.password })
  await expect(page.getByRole('heading', { level: 1, name: 'Connections' })).toBeVisible()
  await expect(page).toHaveURL(/\/connections$/)

  await page.getByRole('button', { name: /^User menu:/ }).click()
  await expect(page.getByText(admin.email)).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible()

  // The old session is gone on the server too.
  await page.goto('/dashboards')
  await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeVisible()
  expect((await page.request.get('/api/auth/me')).status()).toBe(401)
})
