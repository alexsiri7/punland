import type { Page, Route } from '@playwright/test';
import { SESSION_KEY } from '../../src/services/auth';
import { SAVE_KEY as LEGACY_SAVE_KEY } from '../../src/services/save';
import { PLAYER_KEY } from '../../src/services/player';
import { E2E_SESSION, expect, test } from './fixtures';

// openspec/specs/accounts/spec.md. Google is stubbed: its sign-in page answers at once with a
// redirect back to the game's /auth/callback carrying a made-up code, as Google does after the player picks an
// account. The backend is stubbed too (fixtures.ts).

// Named to sort last, and run as one serial group: CI splits the e2e tests into four shards by
// count, so these go in at the end rather than pushing every other test along a shard.
test.use({ signedIn: false });
test.describe.configure({ mode: 'serial' });

const API = (path: string) => (url: URL) => url.hostname.startsWith('punland-api') && url.pathname === path;
const CLIENT_ID = 'e2e-client.apps.googleusercontent.com';

async function signInIsSetUp(page: Page, clientId: string | null = CLIENT_ID): Promise<void> {
  await page.route(API('/auth/config'), (route) => route.fulfill({ json: { google_client_id: clientId } }));
}

/** Google's sign-in: back to the redirect URI it was asked for, with a code and the state. */
async function stubGoogle(page: Page): Promise<{ asked: URLSearchParams[] }> {
  const asked: URLSearchParams[] = [];
  await page.route('https://accounts.google.com/o/oauth2/v2/auth**', (route: Route) => {
    const params = new URL(route.request().url()).searchParams;
    asked.push(params);
    const back = new URL(params.get('redirect_uri')!);
    back.search = new URLSearchParams({ state: params.get('state')!, code: 'google-code' }).toString();
    return route.fulfill({ status: 302, headers: { location: back.href } });
  });
  return { asked };
}

/** The backend's answer to a sign-in, and the bodies it was sent. */
async function stubSignIn(page: Page, status = 200, body: unknown = E2E_SESSION): Promise<unknown[]> {
  const sent: unknown[] = [];
  await page.route(API('/auth/google'), (route) => {
    sent.push(route.request().postDataJSON());
    return route.fulfill({ status, json: body });
  });
  return sent;
}

test('Sign-in not set up: the title screen says so and offers nothing to play', async ({ page }) => {
  await signInIsSetUp(page, null);
  await page.goto('/');
  await expect(page.getByText("Sign-in isn't set up yet.")).toBeVisible();
  await expect(page.getByRole('button', { name: 'New game' })).toBeHidden();
  await expect(page.getByRole('button', { name: 'Sign in with Google' })).toBeHidden();
});

test('Not signed in: only "Sign in with Google" is offered', async ({ page }) => {
  await signInIsSetUp(page);
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Sign in with Google' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'New game' })).toBeHidden();
  await expect(page.getByRole('button', { name: 'Continue' })).toBeHidden();
});

test('Signing in: the title screen offers New game and shows who is signed in', async ({ page }) => {
  await signInIsSetUp(page);
  const google = await stubGoogle(page);
  const sent = await stubSignIn(page);
  await page.goto('/');
  await page.getByRole('button', { name: 'Sign in with Google' }).click();
  await expect(page.getByRole('button', { name: 'New game' })).toBeVisible();
  await expect(page.getByText('Signed in as E2E Cat')).toBeVisible();
  // Google was asked by the client id, for an ID token, with a nonce the backend is told.
  const asked = google.asked[0]!;
  expect(asked.get('client_id')).toBe(CLIENT_ID);
  expect(asked.get('response_type')).toBe('code');
  expect(asked.get('redirect_uri')).toBe(`${new URL(page.url()).origin}/auth/callback`);
  expect(sent).toEqual([{ code: 'google-code', nonce: asked.get('nonce') }]);
  // The code is out of the address.
  expect(new URL(page.url()).hash).toBe('');
  expect(new URL(page.url()).search).toBe('');
  await page.screenshot({ path: test.info().outputPath('signed-in.png') });
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(page.locator('#game')).toHaveAttribute('data-scene', /.+/);
});

test('Someone else on the dev site: dev access is for collaborators', async ({ page, problems }) => {
  await signInIsSetUp(page);
  await stubGoogle(page);
  await stubSignIn(page, 403, { detail: 'dev-collaborators-only' });
  await page.goto('/');
  await page.getByRole('button', { name: 'Sign in with Google' }).click();
  await expect(page.getByText('Dev access is for collaborators.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'New game' })).toBeHidden();
  await page.screenshot({ path: test.info().outputPath('dev-only.png') });
  // The refusal is a 403, which the browser logs; that one is expected here.
  await expect.poll(() => problems.some((p) => p.includes('status of 403'))).toBe(true);
  const refused = problems.findIndex((p) => p.includes('status of 403'));
  expect(refused).toBeGreaterThanOrEqual(0);
  problems.splice(refused, 1);
});

test('Signing out: the title screen asks to sign in again', async ({ page }) => {
  await signInIsSetUp(page);
  // Signed in once: the seed is written on the first load only, so signing out sticks.
  await page.addInitScript(
    ([key, value]) => {
      if (sessionStorage.getItem('seeded') !== null) return;
      localStorage.setItem(key, value);
      sessionStorage.setItem('seeded', '1');
    },
    [SESSION_KEY, JSON.stringify(E2E_SESSION)] as const,
  );
  await page.goto('/');
  await expect(page.getByText('Signed in as E2E Cat')).toBeVisible();
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page.getByRole('button', { name: 'Sign in with Google' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'New game' })).toBeHidden();
  expect(await page.evaluate((key) => localStorage.getItem(key), SESSION_KEY)).toBeNull();
});

test('Importing the old game: Continue resumes the game played before sign-in', async ({ page }) => {
  const old = '6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94';
  const save = JSON.stringify({ version: 1, room: 'opening', savedAt: new Date().toISOString() });
  await page.addInitScript(
    ([saveKey, playerKey, player, game, sessionKey, session]) => {
      if (sessionStorage.getItem('seeded') !== null) return;
      localStorage.setItem(saveKey, game);
      localStorage.setItem(playerKey, player);
      localStorage.setItem(sessionKey, session);
      sessionStorage.setItem('seeded', '1');
    },
    [LEGACY_SAVE_KEY, PLAYER_KEY, old, save, SESSION_KEY, JSON.stringify(E2E_SESSION)] as const,
  );
  const imported: unknown[] = [];
  await page.route(API('/saves/import'), (route) => {
    imported.push(route.request().postDataJSON());
    return route.fulfill({ status: 204, body: '' });
  });
  await page.route(API('/saves'), (route) => route.fulfill({ status: 204, body: '' }));
  await page.goto('/');
  await expect(page.getByText('Bring the game you played here before into your Google account?')).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('import-offer.png') });
  await page.getByRole('button', { name: 'Bring it in' }).click();
  await expect.poll(() => imported).toEqual([{ player: old, game: JSON.parse(save) }]);
  const cont = page.getByRole('button', { name: 'Continue' });
  await expect(cont).toBeVisible();
  await cont.click();
  await expect(page.locator('#game')).toHaveAttribute('data-scene', 'opening');
  // The old game is the account's now: it is not offered again.
  expect(await page.evaluate((key) => localStorage.getItem(key), LEGACY_SAVE_KEY)).toBeNull();
});
