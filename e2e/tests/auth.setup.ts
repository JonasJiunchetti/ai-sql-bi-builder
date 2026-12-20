import { test as setup } from '@playwright/test'

import { ADMIN_STATE, adminCredentials, signInThroughApi } from './helpers'

setup('sign in as the e2e admin', async ({ request }) => {
  await signInThroughApi(request, adminCredentials())
  await request.storageState({ path: ADMIN_STATE })
})
