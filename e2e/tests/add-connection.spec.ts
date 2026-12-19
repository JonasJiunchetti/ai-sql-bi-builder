import { expect, test } from '@playwright/test'

import { samplePassword, uniqueName } from './helpers'

test('add a connection, test it, save it and see its schema', async ({ page }, testInfo) => {
  const name = uniqueName('E2E manual', testInfo)

  await page.goto('/connections')
  await page.getByRole('button', { name: 'Add connection' }).click()

  const form = page.getByRole('form', { name: 'New connection' })
  await form.getByLabel('Name').fill(name)
  await form.getByLabel('Database').fill('sampledb')
  await form.getByLabel('Host').fill('sampledb')
  await form.getByLabel('Port').fill('5432')
  await form.getByLabel('User').fill('sample_reader')
  await form.getByLabel('Password').fill(samplePassword())
  await form.getByLabel('TLS mode').selectOption('disable')

  await form.getByRole('button', { name: 'Test connection' }).click()
  await expect(page.getByText('The connection works.')).toBeVisible()

  await form.getByRole('button', { name: 'Save connection' }).click()
  const link = page.getByRole('link', { name, exact: true })
  await expect(link).toBeVisible()

  await link.click()
  await expect(page.getByRole('heading', { level: 1, name })).toBeVisible()
  await expect(page.getByText('supply_chain_products')).toBeVisible()
})
