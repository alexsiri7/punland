import { test as base, expect } from '@playwright/test';
import { accountSaveKey, SESSION_KEY } from '../../src/services/auth';

/**
 * Every test plays signed in (accounts spec) unless it says `test.use({ signedIn: false })`:
 * a session is put in this browser's storage before the page loads, as the game keeps one after
 * Google's sign-in. The backend is stubbed, so the session's token is never checked; nothing in
 * the build is test-only, and a real backend refuses this token like any other it didn't sign.
 */
export const E2E_ACCOUNT = 'e2e-account';
export const E2E_SESSION = {
  token: 'e2e-session-token',
  expires_at: 4_102_444_800,
  name: 'E2E Cat',
  email: 'e2e@example.com',
  site: 'prod',
  account: E2E_ACCOUNT,
};
/** Where the game keeps the signed-in test account's save in this browser. */
export const SAVE_KEY = accountSaveKey(E2E_ACCOUNT);

/**
 * Shared fixture: every e2e test fails on uncaught page errors, console errors
 * and CSP violations, so a feature that breaks the production CSP is caught.
 * The backend API is stubbed unless a test overrides the route.
 */
export const test = base.extend<{ problems: string[]; signedIn: boolean }>({
  signedIn: [true, { option: true }],
  problems: [
    async ({ page, signedIn }, use) => {
      const problems: string[] = [];
      page.on('pageerror', (e) => problems.push(`pageerror: ${e.message}`));
      page.on('console', (m) => {
        if (m.type() === 'error') problems.push(`console: ${m.text()}`);
      });
      await page.addInitScript(() => {
        document.addEventListener('securitypolicyviolation', (e) => {
          console.error(`CSP violation: ${e.violatedDirective} ${e.blockedURI}`);
        });
      });
      await page.route('https://punland-api.interstellarai.net/**', (route) =>
        route.fulfill({ status: 200, contentType: 'application/json', body: '{"status":"ok"}' }),
      );
      if (signedIn) {
        await page.addInitScript(
          ([key, session]) => {
            try {
              localStorage.setItem(key, session);
            } catch {
              // A document with no storage (an opaque origin): nothing to sign in there.
            }
          },
          [SESSION_KEY, JSON.stringify(E2E_SESSION)] as const,
        );
      }
      await use(problems);
      expect(problems, 'page errors, console errors or CSP violations').toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };
