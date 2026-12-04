import { defineConfig, devices } from '@playwright/test';

// End-to-end tests run against the production build (dist/) served by
// tests/serve.mjs, which applies public/_headers, so they run under the real CSP.
// Run `npm run build` first (CI does). PLAYWRIGHT_PORT picks another port, so a local run
// doesn't reuse a server someone else left on 4173.
const PORT = Number(process.env.PLAYWRIGHT_PORT ?? 4173);
// PLAYWRIGHT_LAVAPIPE (CI sets it, with VK_ICD_FILENAMES on Mesa's lavapipe) has Chromium draw
// WebGL through ANGLE's Vulkan backend on llvmpipe instead of its own SwiftShader: on a hosted
// runner's four cores that draws frames several times faster, and every test waits on drawn
// frames. tests/webgl-check.ts fails the run if Chromium fell back to SwiftShader anyway.
const LAVAPIPE = !!process.env.PLAYWRIGHT_LAVAPIPE;

export default defineConfig({
  testDir: 'tests/e2e',
  globalSetup: './tests/webgl-check.ts',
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
    launchOptions: LAVAPIPE ? { args: ['--use-angle=vulkan', '--enable-features=Vulkan', '--ignore-gpu-blocklist'] } : {},
  },
  // The phones (scenes spec, "Playing on a phone") run only mobile.spec.ts, in Chromium (CI
  // installs only that browser), each turned sideways and upright by the tests.
  projects: [
    { name: 'desktop-chromium', use: { ...devices['Desktop Chrome'] }, testIgnore: /mobile\.spec\.ts/ },
    {
      name: 'iphone-13',
      use: { ...devices['iPhone 13'], browserName: 'chromium' },
      testMatch: /mobile\.spec\.ts/,
    },
    { name: 'galaxy-s8', use: { ...devices['Galaxy S8'] }, testMatch: /mobile\.spec\.ts/ },
  ],
  webServer: {
    command: `node tests/serve.mjs ${PORT}`,
    url: `http://127.0.0.1:${PORT}/`,
    reuseExistingServer: !process.env.CI,
  },
});
