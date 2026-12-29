import type { Page, Route } from '@playwright/test';
import { accountSaveKey, SESSION_KEY } from '../../src/services/auth';
import { SAVE_KEY as LEGACY_SAVE_KEY } from '../../src/services/save';
import { PLAYER_KEY } from '../../src/services/player';
import { readFile } from 'node:fs/promises';
import { E2E_SESSION, expect, test } from './fixtures';
import {
  arrive,
  clickHotspot,
  content,
  conversation,
  inventoryItem,
  skipLines,
  stubDialogue,
  talkTo,
} from './play';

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
  await page.route(API('/saves'), (route) => {
    if (route.request().method() === 'PUT') imported.push(route.request().postDataJSON());
    return route.fulfill({ status: 204, body: '' });
  });
  await page.goto('/');
  await expect(page.getByText('Bring the game you played here before into your Google account?')).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('import-offer.png') });
  await page.getByRole('button', { name: 'Bring it in' }).click();
  await expect.poll(() => imported).toEqual([JSON.parse(save)]);
  const cont = page.getByRole('button', { name: 'Continue' });
  await expect(cont).toBeVisible();
  await cont.click();
  await expect(page.locator('#game')).toHaveAttribute('data-scene', 'opening');
  // The old game is the account's now: it is not offered again.
  expect(await page.evaluate((key) => localStorage.getItem(key), LEGACY_SAVE_KEY)).toBeNull();
  expect(await page.evaluate((key) => localStorage.getItem(key), PLAYER_KEY)).toBeNull();
});

// Requirement: The offer is for the account it was made to.
for (const answer of ['Bring it in', 'Not now']) {
  test(`The account leaves while the offer waits: after deleting and signing in again, "${answer}" brings nothing in`, async ({ page }) => {
    test.slow();
    await signInIsSetUp(page);
    await page.addInitScript((items) => {
      if (sessionStorage.getItem('signed-in') !== null) return;
      for (const [key, value] of Object.entries(items)) localStorage.setItem(key, value);
      sessionStorage.setItem('signed-in', '1');
    }, { [SESSION_KEY]: JSON.stringify(E2E_SESSION), [LEGACY_SAVE_KEY]: saved, [PLAYER_KEY]: OLD_PLAYER });
    await page.route(API('/saves'), (route) => route.fulfill({ status: 204, body: '' }));
    const imports: string[] = [];
    page.on('request', (request) => {
      if (request.method() === 'PUT' && new URL(request.url()).pathname === '/saves') imports.push(request.method());
    });
    await page.goto('/');
    const offered = page.getByRole('button', { name: answer });
    await expect(offered).toBeVisible();
    await deleteInAnotherTab(page, E2E_SESSION);

    const reloaded = page.waitForEvent('load');
    await offered.click();
    await reloaded;
    // Afresh: the old game, still here, is offered to the account as it is now.
    await expect(offered).toBeVisible();
    await expect(page.getByRole('button', { name: 'New game' })).toBeHidden();
    expect(imports).toEqual([]);
    expect(await kept(page, ACCOUNT_SAVE)).toBeNull();
    expect(await kept(page, LEGACY_SAVE_KEY)).toBe(saved);
  });
}

// Requirements: Your data, Deleting your data.

const OLD_PLAYER = '6f1c0e2a-4b7d-4c1e-9a53-2d8e7f0b1c94';
/** Settings' Character AI choice (app/characterAi.ts, which only the build can load). */
const CHARACTER_AI_KEY = 'punland.characterAi';
const ACCOUNT_SAVE = accountSaveKey(E2E_SESSION.account);
const saved = JSON.stringify({ version: 1, room: 'opening', savedAt: '2026-11-01T10:00:00.000Z' });

/** Opens /?your-data signed in once (signing out sticks), with the account's save and `more` in this browser. */
async function openYourData(page: Page, more: Record<string, string> = {}): Promise<{ requests: string[]; tokens: (string | undefined)[] }> {
  await signInIsSetUp(page);
  await page.addInitScript(
    (items) => {
      if (sessionStorage.getItem('seeded') !== null) return;
      for (const [key, value] of Object.entries(items)) localStorage.setItem(key, value);
      sessionStorage.setItem('seeded', '1');
    },
    { [SESSION_KEY]: JSON.stringify(E2E_SESSION), [ACCOUNT_SAVE]: saved, ...more },
  );
  const requests: string[] = [];
  const tokens: (string | undefined)[] = [];
  await page.route(API('/account/data'), (route) => {
    const method = route.request().method();
    if (method === 'OPTIONS') return route.fallback();
    requests.push(`${method} ${new URL(route.request().url()).search}`);
    tokens.push(route.request().headers()['authorization']);
    return method === 'DELETE' ? route.fulfill({ status: 204, body: '' }) : route.fulfill({ json: { saves: [{ slot: 0 }] } });
  });
  await page.goto('/?your-data');
  await expect(yourData(page)).toBeVisible();
  return { requests, tokens };
}

const yourData = (page: Page) => page.getByRole('dialog', { name: 'Your data' });
const kept = (page: Page, key: string) => page.evaluate((k) => localStorage.getItem(k), key);

test('Downloading my data: one file with what the backend answers', async ({ page }) => {
  const { requests } = await openYourData(page);
  await page.screenshot({ path: test.info().outputPath('your-data.png') });
  const downloading = page.waitForEvent('download');
  await yourData(page).getByRole('button', { name: 'Download my data' }).click();
  const download = await downloading;
  expect(download.suggestedFilename()).toMatch(/^punland-data-.+\.json$/);
  expect(JSON.parse(await readFile(await download.path(), 'utf8'))).toEqual({ saves: [{ slot: 0 }] });
  expect(requests).toEqual(['GET ']);
  await yourData(page).getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('button', { name: 'Continue' })).toBeVisible();
});

test('Deleting my data: after confirming, nothing is kept here and the title asks to sign in', async ({ page }) => {
  const { requests } = await openYourData(page);
  await yourData(page).getByRole('button', { name: 'Delete all my data…' }).click();
  await expect(yourData(page)).toContainText("can't be undone");
  await page.screenshot({ path: test.info().outputPath('your-data-confirm.png') });
  expect(requests).toEqual([]);
  await yourData(page).getByRole('button', { name: 'Delete everything' }).click();
  await expect(yourData(page).getByRole('status')).toHaveText(
    "Your data has been deleted, and you're signed out. If your game is still open in another tab, it no longer saves: reload that tab.",
  );
  expect(requests).toEqual(['DELETE ']);
  expect(await kept(page, SESSION_KEY)).toBeNull();
  expect(await kept(page, ACCOUNT_SAVE)).toBeNull();
  // Escape leaves for the title screen, as Close does.
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'Sign in with Google' })).toBeVisible();
  expect(new URL(page.url()).search).toBe('');
});

test('Changing my mind: nothing is deleted, and the player stays signed in', async ({ page }) => {
  const { requests } = await openYourData(page);
  await yourData(page).getByRole('button', { name: 'Delete all my data…' }).click();
  await expect(yourData(page).getByRole('button', { name: 'Keep my data' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(yourData(page).getByRole('button', { name: 'Download my data' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(yourData(page)).toBeHidden();
  await expect(page.getByText('Signed in as E2E Cat')).toBeVisible();
  expect(requests).toEqual([]);
  expect(await kept(page, ACCOUNT_SAVE)).toBe(saved);
  // The title screen's own button opens it again.
  await page.getByRole('button', { name: 'Your data' }).click();
  await expect(yourData(page)).toBeVisible();
});

for (const include of [false, true]) {
  test(`A game from before sign-in: ${include ? 'downloaded too when ticked' : 'not downloaded unless ticked'}`, async ({ page }) => {
    const { requests } = await openYourData(page, { [LEGACY_SAVE_KEY]: saved, [PLAYER_KEY]: OLD_PLAYER });
    if (include) await yourData(page).getByRole('checkbox', { name: 'Include the game played in this browser before sign-in' }).check();
    const downloading = page.waitForEvent('download');
    await yourData(page).getByRole('button', { name: 'Download my data' }).click();
    const download = await downloading;
    await expect(yourData(page).getByRole('status')).toHaveText('Your data has been downloaded.');
    const file = JSON.parse(await readFile(await download.path(), 'utf8'));
    const parsedSaved = JSON.parse(saved);
    expect(file.saves).toEqual(
      include ? [{ slot: 0 }, { site: null, slot: null, game: parsedSaved, updated_at: parsedSaved.savedAt }] : [{ slot: 0 }],
    );
    expect(requests).toEqual(['GET ']);
    expect(await kept(page, PLAYER_KEY)).toBe(OLD_PLAYER);
  });

  test(`A game from before sign-in: ${include ? 'deleted too when ticked' : 'left alone unless ticked'}`, async ({ page }) => {
    const { requests } = await openYourData(page, { [LEGACY_SAVE_KEY]: saved, [PLAYER_KEY]: OLD_PLAYER });
    const box = yourData(page).getByRole('checkbox', { name: 'Include the game played in this browser before sign-in' });
    await expect(box).not.toBeChecked();
    if (include) await box.check();
    await yourData(page).getByRole('button', { name: 'Delete all my data…' }).click();
    await yourData(page).getByRole('button', { name: 'Delete everything' }).click();
    await expect(yourData(page).getByRole('status')).toContainText('has been deleted');
    expect(requests).toEqual(['DELETE ']);
    expect(await kept(page, PLAYER_KEY)).toBe(include ? null : OLD_PLAYER);
    expect(await kept(page, LEGACY_SAVE_KEY)).toBe(include ? null : saved);
  });
}

test('Someone else signed in from another tab: only the data of the account shown is downloaded and deleted', async ({ page }) => {
  const { requests, tokens } = await openYourData(page);
  const other = JSON.stringify({ ...E2E_SESSION, token: 'other-token', name: 'Other Cat', account: 'other-account' });
  const otherSave = accountSaveKey('other-account');
  // Storage is all another tab's sign-in changes in this one.
  await page.evaluate((items) => items.forEach(([key, value]) => localStorage.setItem(key!, value!)), [
    [SESSION_KEY, other],
    [otherSave, saved],
  ]);
  await yourData(page).getByRole('button', { name: 'Download my data' }).click();
  await expect(yourData(page).getByRole('status')).toHaveText('Your data has been downloaded.');
  await yourData(page).getByRole('button', { name: 'Delete all my data…' }).click();
  await yourData(page).getByRole('button', { name: 'Delete everything' }).click();
  await expect(yourData(page).getByRole('status')).toContainText('The data of E2E Cat has been deleted.');
  await expect(yourData(page).getByRole('status')).toContainText("If E2E Cat's game is still open in another tab, it no longer saves");
  await page.screenshot({ path: test.info().outputPath('your-data-other-account.png') });
  expect(requests).toEqual(['GET ', 'DELETE ']);
  expect(tokens).toEqual(Array(2).fill(`Bearer ${E2E_SESSION.token}`));
  expect(await kept(page, ACCOUNT_SAVE)).toBeNull();
  expect(await kept(page, SESSION_KEY)).toBe(other);
  expect(await kept(page, otherSave)).toBe(saved);
  await yourData(page).getByRole('button', { name: 'Close' }).click();
  await expect(page.getByText('Signed in as Other Cat')).toBeVisible();
});

/** Opens another tab of the browser, deletes the player's data there, and signs `account` in. */
async function deleteInAnotherTab(page: Page, account: typeof E2E_SESSION): Promise<void> {
  const other = await page.context().newPage();
  await openYourData(other);
  await yourData(other).getByRole('button', { name: 'Delete all my data…' }).click();
  await yourData(other).getByRole('button', { name: 'Delete everything' }).click();
  await expect(yourData(other).getByRole('status')).toContainText('has been deleted');
  // Storage is all a sign-in changes in the other tabs.
  await other.evaluate(([key, value]) => localStorage.setItem(key!, value!), [SESSION_KEY, JSON.stringify(account)]);
  await other.close();
}

for (const [who, account] of [
  ['the player signs in again', E2E_SESSION],
  ['someone else signs in', { ...E2E_SESSION, token: 'other-token', name: 'Other Cat', account: 'other-account' }],
] as const) {
  test(`A game still open in another tab: after deleting, when ${who}, it saves and sends nothing as them`, async ({ page }) => {
    test.slow();
    await signInIsSetUp(page);
    await page.addInitScript(([key, value]) => {
      if (sessionStorage.getItem('signed-in') !== null) return;
      localStorage.setItem(key!, value!);
      sessionStorage.setItem('signed-in', '1');
    }, [SESSION_KEY, JSON.stringify(E2E_SESSION)]);
    const sent: { path: string; token: string | undefined }[] = [];
    page.on('request', (request) => {
      const url = new URL(request.url());
      if (!url.hostname.startsWith('punland-api') || request.method() === 'OPTIONS' || request.method() === 'GET') return;
      sent.push({ path: url.pathname, token: request.headers()['authorization'] });
    });
    await page.route(API('/telemetry'), (route) => route.fulfill({ status: 204, body: '' }));
    await stubDialogue(page, () => ({ line: 'Evening.', options: [{ text: 'Evening.' }], ended: false }));
    await arrive(page);
    await expect.poll(() => sent.find((r) => r.path === '/saves')?.token).toBe(`Bearer ${E2E_SESSION.token}`);

    await deleteInAnotherTab(page, account);
    expect(await kept(page, ACCOUNT_SAVE)).toBeNull();
    sent.length = 0;
    await talkTo(page, /^tina turnip$/i);
    await expect(conversation(page)).toContainText('Evening.');
    await conversation(page).getByRole('button', { name: 'Leave' }).click();
    await skipLines(page);
    await clickHotspot(page, content.mapStand);
    await expect(inventoryItem(page, content.mapItem)).toBeAttached();
    // What waits goes as the page is left.
    await page.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    for (const path of ['/saves', '/dialogue/turn', '/telemetry']) {
      await expect.poll(() => sent.map((r) => r.path), `the open game tries ${path}`).toContain(path);
    }
    expect(sent.filter((r) => r.token !== undefined)).toEqual([]);
    expect(await kept(page, ACCOUNT_SAVE)).toBeNull();
    expect(await kept(page, accountSaveKey(account.account))).toBeNull();
  });
}

test('A game still open, with a model on the device: once someone else signs in, a chat turn carries no session', async ({ page }) => {
  test.slow();
  await signInIsSetUp(page);
  await page.addInitScript(([session, ai]) => {
    if (sessionStorage.getItem('signed-in') !== null) return;
    localStorage.setItem(session![0]!, session![1]!);
    localStorage.setItem(ai![0]!, ai![1]!);
    sessionStorage.setItem('signed-in', '1');
  }, [[SESSION_KEY, JSON.stringify(E2E_SESSION)], [CHARACTER_AI_KEY, 'chrome']]);
  // Chrome's built-in model, and a backend that answers whoever asks, so the turn goes all the way.
  await page.addInitScript(() => {
    (window as unknown as { LanguageModel: unknown }).LanguageModel = {
      availability: async () => 'available',
      create: async () => ({ inputQuota: 4096, prompt: async () => '{"line":"Evening.","options":["A.","B.","C."]}', destroy() {} }),
    };
  });
  const sent: { path: string; token: string | undefined }[] = [];
  const answer = (path: string, json: unknown) =>
    page.route(API(path), (route) => {
      if (route.request().method() === 'OPTIONS') return route.fallback();
      sent.push({ path, token: route.request().headers()['authorization'] });
      return route.fulfill({ json });
    });
  await answer('/dialogue/prompt', { messages: [{ role: 'user', content: 'Hello.' }], tools: [], offered: [], opening: true, done: false });
  await answer('/dialogue/evaluate', {
    parsed: true,
    outcome: { line: 'Evening.', options: [{ text: 'Evening.' }], ended: false },
    fired: [],
    rejected_tool_calls: [],
    offered: [],
    opening: true,
    history: [],
  });
  await arrive(page);
  // Storage is all another tab's sign-in changes in this one.
  await page.evaluate(([key, value]) => localStorage.setItem(key!, value!), [
    SESSION_KEY,
    JSON.stringify({ ...E2E_SESSION, token: 'other-token', name: 'Other Cat', account: 'other-account' }),
  ]);
  await talkTo(page, /^tina turnip$/i);
  await expect(conversation(page)).toContainText('Evening.');
  expect(sent).toEqual([
    { path: '/dialogue/prompt', token: undefined },
    { path: '/dialogue/evaluate', token: undefined },
  ]);
});

test('A title screen still open in another tab: after deleting and signing in again, New game loads it afresh', async ({ page }) => {
  await signInIsSetUp(page);
  await page.addInitScript(([key, value]) => {
    if (sessionStorage.getItem('signed-in') !== null) return;
    localStorage.setItem(key!, value!);
    sessionStorage.setItem('signed-in', '1');
  }, [SESSION_KEY, JSON.stringify(E2E_SESSION)]);
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'New game' })).toBeVisible();
  await deleteInAnotherTab(page, E2E_SESSION);
  // A game saved since the deletion, which the stale tab's New game must not clear.
  await page.evaluate(([key, value]) => localStorage.setItem(key!, value!), [ACCOUNT_SAVE, saved]);
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(page.getByRole('button', { name: 'Continue' })).toBeVisible();
  await expect(page.locator('#game')).toBeHidden();
  expect(await kept(page, ACCOUNT_SAVE)).toBe(saved);
});

test('A deletion the server refuses: says so, and the player stays signed in', async ({ page, problems }) => {
  await openYourData(page);
  await page.route(API('/account/data'), (route) => route.fulfill({ status: 503, json: { detail: 'unavailable' } }));
  await yourData(page).getByRole('button', { name: 'Delete all my data…' }).click();
  await yourData(page).getByRole('button', { name: 'Delete everything' }).click();
  await expect(yourData(page).getByRole('status')).toContainText('your data may still be there');
  expect(await kept(page, SESSION_KEY)).not.toBeNull();
  expect(await kept(page, ACCOUNT_SAVE)).toBe(saved);
  const refused = problems.findIndex((p) => p.includes('status of 503'));
  expect(refused).toBeGreaterThanOrEqual(0);
  problems.splice(refused, 1);
});

// Requirement: Privacy policy.

test('Reading the privacy page: it says how to have data deleted and links to Your data', async ({ page }) => {
  await signInIsSetUp(page);
  await page.goto('/privacy');
  await expect(page.getByRole('heading', { name: 'Privacy policy' })).toBeVisible();
  await expect(page.getByText('contact us at the email address shown')).toBeVisible();
  const link = page.getByRole('link', { name: 'Your data', exact: true });
  await expect(link).toHaveAttribute('href', '/?your-data');
  await link.click();
  await expect(page.getByRole('button', { name: 'Sign in with Google' })).toBeVisible();
});
