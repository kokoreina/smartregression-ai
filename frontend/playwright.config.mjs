import { defineConfig } from '@playwright/test'

const port = process.env.SMARTREGRESSION_TEST_PORT || '5173'
const baseURL = `http://127.0.0.1:${port}`

export default defineConfig({
  testDir: './tests',
  outputDir: '../var/uiux-playwright',
  timeout: 30_000,
  workers: 2,
  use: { baseURL, viewport: { width: 1440, height: 1000 }, trace: 'retain-on-failure', screenshot: 'only-on-failure', launchOptions: { executablePath: process.env.SMARTREGRESSION_TEST_CHROMIUM } },
  webServer: { command: `npm run dev -- --port ${port} --strictPort`, url: baseURL, reuseExistingServer: !process.env.SMARTREGRESSION_TEST_PORT },
})
