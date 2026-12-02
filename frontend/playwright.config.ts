import { defineConfig, devices } from '@playwright/test';

// End-to-end tests run against the production build (dist/) served by
// tests/serve.mjs, which applies public/_headers, so they run under the real CSP.
// Run `npm run build` first (CI does).
const PORT = 4173;

export default defineConfig({
  testDir: 'tests/e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  // The opening's cutscenes and the cop's lines take a while to skip through on the way up the
  // road: 60s per test (test.slow() triples it).
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  // CI draws WebGL in software (no GPU), and the game's walking and dialogue run off drawn
  // frames. Two tests in parallel on a hosted runner starve each other's frames once the
  // sculpted models land, so clicks and walks time out; one at a time keeps them green.
  workers: process.env.CI ? 1 : undefined,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'desktop-chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: `node tests/serve.mjs ${PORT}`,
    url: `http://127.0.0.1:${PORT}/`,
    reuseExistingServer: !process.env.CI,
  },
});
