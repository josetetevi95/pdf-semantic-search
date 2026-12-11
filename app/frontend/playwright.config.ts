import { env } from 'node:process'
import { defineConfig } from '@playwright/test'

const preview = 'http://127.0.0.1:4173'

export default defineConfig({
  testDir: './e2e',
  use: {
    baseURL: env.PDF_SEARCH_TEST_URL || preview,
    channel: env.PDF_SEARCH_TEST_BROWSER_CHANNEL,
  },
  webServer: env.PDF_SEARCH_TEST_URL ? undefined : {
    command: 'npm run build && npm run preview -- --host 127.0.0.1 --port 4173 --strictPort',
    url: preview,
  },
})
