import { defineConfig, devices } from '@playwright/test'

import { ADMIN_STATE } from './tests/helpers'

export default defineConfig({
  testDir: './tests',
  outputDir: 'test-results',
  fullyParallel: true,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://proxy',
    trace: 'retain-on-failure',
  },
  projects: [
    // Signs in once as the throwaway admin that bin/dev e2e creates (F010).
    { name: 'sign-in', testMatch: /auth\.setup\.ts/ },
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], storageState: ADMIN_STATE },
      dependencies: ['sign-in'],
      testIgnore: /settings\.spec\.ts/,
    },
    // Settings apply to every request, so their spec runs alone, after all the others (F016).
    {
      name: 'settings',
      testMatch: /settings\.spec\.ts/,
      use: { ...devices['Desktop Chrome'], storageState: ADMIN_STATE },
      dependencies: ['chromium'],
    },
  ],
})
