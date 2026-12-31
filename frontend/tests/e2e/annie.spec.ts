import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  asPattern,
  bundleProblem,
  content,
  conversation,
  game,
  goalAsk,
  hotspotIn,
  hotspotText,
  itemText,
  lineAt,
  stubDialogue,
  talkTo,
  tuneStoryBundle,
} from './play';

// Acceptance tests for "Playing from Annie" in openspec/specs/bundle-loading/spec.md: the dev
// site reads a game straight from Annie's export, with the token the author connected it with.

type Json = Record<string, any>;
const TOKEN = `annie_pat_${'a'.repeat(43)}`;
const REVOKED = `annie_pat_${'b'.repeat(43)}`;
const EXPORT = 'https://annie.interstellarai.net/api/projects/p1/game/export';

/** Annie, answering the export with Tune Story's bundle (edited), for TOKEN only. */
async function annie(page: Page, edit?: (files: Json) => void): Promise<string[]> {
  const bundle = tuneStoryBundle();
  const json: Json = { 'manifest.json': bundle.manifest, ...structuredClone(bundle.json) };
  edit?.(json);
  const tokens: string[] = [];
  await page.route(EXPORT, async (route) => {
    const auth = route.request().headers().authorization ?? '';
    tokens.push(auth);
    const headers = { 'Access-Control-Allow-Origin': '*' };
    if (auth !== `Bearer ${TOKEN}`) return route.fulfill({ status: 401, headers, json: { error: 'Unauthorized' } });
    const files = Object.entries(json).map(([path, value]) => ({ path, encoding: 'utf8', content: JSON.stringify(value) }));
    return route.fulfill({ headers, json: { files, warnings: [] } });
  });
  return tokens;
}

test('Playing from Annie', async ({ page }) => {
  // Requirement: Playing from Annie. With a connected token, the game is read from Annie's
  // export, offered on the title screen, and the token leaves the address bar.
  test.slow();
  await annie(page, (files) => {
    files['content/rooms/coach-station.json'].hint = 'Edited in Annie a moment ago.';
  });
  await page.goto(`/#annie=p1&token=${TOKEN}`);
  await expect(page).toHaveURL(/#annie=p1$/);
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'coach-station');
  await expect(page.getByText('Edited in Annie a moment ago.')).toBeAttached();
});

test.skip('Playing a conversation from Annie with its sheet', async ({ page }) => {
  // Character AI removed: all chats run deterministically from written trees/chats without calling /dialogue/turn.
  // Requirement: Playing from Annie. A conversation's turns carry the Annie project and token,
  // so the backend plays the character's sheet from Annie.
  await annie(page);
  const turns: Json[] = [];
  await stubDialogue(page, (body) => {
    turns.push(body);
    return { line: 'What can I get you?', options: [], ended: false };
  });
  await page.goto(`/#annie=p1&token=${TOKEN}&room=pub&talk=bartender`);
  // The pub's crowd takes seconds to load on CI's software rendering before the first line can come.
  await expect(conversation(page)).toContainText('What can I get you?', { timeout: 20_000 });
  expect(turns[0]).toMatchObject({ character: 'bartender', annie: { project: 'p1', token: TOKEN } });
});

test('Playing an act from Annie', async ({ page }) => {
  // Requirement: Playing from Annie. `&act=` starts a new game in that act, in the game's start
  // room unless `&room=` says, with nothing an earlier act gives set.
  await annie(page);
  const second = (tuneStoryBundle().json['content/acts.json'] as Json).acts[1].id as string;
  await page.goto(`/#annie=p1&token=${TOKEN}&act=${second}`);
  await expect(game(page)).toHaveAttribute('data-act', second);
  await expect(game(page)).toHaveAttribute('data-scene', 'coach-station');
});

test("Playing an act from Annie that has its own start room", async ({ page }) => {
  // Requirement: Playing from Annie. With no `&room=`, a game started in an act begins in that
  // act's own `start` room (schema 1.34).
  await annie(page, (files) => {
    files['content/acts.json'].acts[1].start = { room: 'pub' };
  });
  const second = (tuneStoryBundle().json['content/acts.json'] as Json).acts[1].id as string;
  await page.goto(`/#annie=p1&token=${TOKEN}&act=${second}`);
  await expect(game(page)).toHaveAttribute('data-act', second);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
});

test("Playing from Annie without a character's sheet", async ({ page }) => {
  // Requirement: Playing from Annie. Its conversations talk from the sheets in the export, so an
  // export without the sheet of a character the player can talk to is refused, naming it (#573).
  await annie(page, (files) => {
    delete files['characters/cop.json'];
  });
  await page.goto(`/#annie=p1&token=${TOKEN}`);
  await expect(bundleProblem(page)).toContainText('characters/cop.json: is missing');
  await expect(page.getByRole('button', { name: 'New game' })).toBeHidden();
});

test('Connecting to Annie', async ({ page, problems }) => {
  // Requirement: Playing from Annie. With no token, or one Annie refuses, the title screen says
  // so and links to Annie's page that connects this browser, carrying the start through.
  const tokens = await annie(page);
  await page.goto('/#annie=p1&room=pub&cutscene=0');
  await expect(bundleProblem(page)).toContainText('not connected to Annie');
  await expect(page.getByRole('link', { name: 'Connect this browser to Annie' })).toHaveAttribute(
    'href',
    'https://annie.interstellarai.net/project/p1/dev-site?room=pub&cutscene=0',
  );
  expect(tokens).toEqual([]);

  await page.goto('about:blank');
  await page.goto(`/#annie=p1&token=${REVOKED}`);
  await expect(bundleProblem(page)).toContainText('token was revoked');
  await expect(page.getByRole('link', { name: 'Connect this browser to Annie' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'New game' })).toBeHidden();
  // The browser logs Annie's 401 itself; that one is expected.
  const expected = problems.findIndex((p) => p.includes('status of 401'));
  if (expected >= 0) problems.splice(expected, 1);
});

test('A link that would replace the connection', async ({ page }) => {
  // Requirement: Playing from Annie. A link to another project than the one this browser is
  // connected to changes nothing until it is confirmed.
  await annie(page);
  const kept = () => page.evaluate(() => [localStorage.getItem('punland.annie.project.v1'), localStorage.getItem('punland.annie.token.v1')]);
  await page.goto(`/#annie=p1&token=${TOKEN}`);
  await expect(page.getByRole('button', { name: 'New game' })).toBeEnabled();
  expect(await kept()).toEqual(['p1', TOKEN]);

  const asked: string[] = [];
  page.once('dialog', (dialog) => {
    asked.push(dialog.message());
    return dialog.dismiss();
  });
  await page.goto('about:blank');
  await page.goto(`/#annie=p2&token=${REVOKED}`);
  await expect(page.getByRole('button', { name: 'New game' })).toBeEnabled();
  expect(asked).toEqual([expect.stringContaining('"p2"')]);
  expect(new URL(page.url()).hash).toBe('');
  expect(await kept()).toEqual(['p1', TOKEN]);
});

test.skip('Fixing a chat in dev mode', async ({ page }) => {
  // Character AI removed: this test drove the chat editor via stubbed /dialogue/turn responses.
  // Requirement: Fixing a chat (scenes spec, "Dev mode"). Playing from Annie on the dev site, the
  // chat drawer's "Edit chat" lists the chat's lines to fix; "Save to Annie" keeps them as the
  // character's written chat, the lines Character AI "Offline" plays.
  // Offered on the dev site whether dev mode is on or not (Alex 2026-12-21).
  await annie(page);
  await stubDialogue(page, (body) =>
    body.reply === null
      ? { line: 'What can I get you?', options: [{ text: 'A milk, please.' }], ended: false }
      : { line: 'Coming right up.', options: [], ended: false },
  );
  const saved: Json[] = [];
  await page.route('https://annie.interstellarai.net/api/projects/p1/game/chats/bartender', async (route) => {
    const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type' };
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    saved.push({ auth: route.request().headers().authorization, body: route.request().postDataJSON() });
    return route.fulfill({ headers, json: { ok: true } });
  });
  await page.goto(`/#annie=p1&token=${TOKEN}&room=pub&talk=bartender`);
  await conversation(page).getByRole('button', { name: /A milk, please/ }).click();
  await expect(conversation(page)).toContainText('Coming right up.');
  await conversation(page).getByRole('button', { name: 'Edit chat' }).click();
  const editor = page.getByRole('dialog', { name: /^Edit chat with/ });
  const boxes = editor.getByRole('textbox');
  await expect(boxes).toHaveCount(3);
  await expect(boxes.nth(0)).toHaveValue('What can I get you?');
  await boxes.nth(2).fill('Coming right up, love.');
  // Requirement: Fixing a chat, "Marking a reply as closing the conversation": offered under an answer only.
  await expect(editor.getByRole('checkbox', { name: 'Closes the conversation' })).toHaveCount(1);
  await editor.getByRole('checkbox', { name: 'Closes the conversation' }).check();
  // Requirement: Fixing a chat, "Saying when an option shows".
  await expect(editor).toContainText('This chat plays when');
  await editor.getByRole('combobox', { name: 'When “A milk, please.” shows' }).selectOption('when');
  await editor.getByRole('combobox', { name: 'Condition', exact: true }).first().selectOption('not:has');
  await editor.getByRole('combobox', { name: 'Condition: which' }).first().selectOption('glass-of-milk');
  await expect(editor.locator('.chat-editor-lines .chat-editor-now')).toHaveText('true now');
  // Requirement: Fixing a chat, "Saying what an option gives".
  await editor.getByRole('button', { name: 'Add what “A milk, please.” gives' }).click();
  await editor.getByRole('combobox', { name: 'Gives', exact: true }).selectOption('place');
  // One not picked yet isn't dropped in silence: nothing is saved until it is.
  await editor.getByRole('button', { name: 'Save to Annie' }).click();
  await expect(editor.getByRole('status')).toContainText('Not saved yet');
  await expect(editor.getByRole('combobox', { name: 'Gives: which' })).toBeFocused();
  expect(saved).toHaveLength(0);
  await editor.getByRole('combobox', { name: 'Gives: which' }).selectOption({ label: hotspotText('map', 'pub') });
  await page.screenshot({ path: '/tmp/punland-chat-editor.png' });
  await editor.getByText(/^Other options here/).click();
  await editor.getByText(/^Other options here/).scrollIntoViewIfNeeded();
  await page.screenshot({ path: '/tmp/punland-chat-editor-others.png' });
  await editor.getByRole('button', { name: 'Save to Annie' }).click();
  await expect(editor.getByRole('status')).toHaveText('Saved to Annie.');
  expect(saved).toHaveLength(1);
  expect(saved[0]!.auth).toBe(`Bearer ${TOKEN}`);
  expect(saved[0]!.body.stage).toMatchObject({
    opening: 'What can I get you?',
    topics: expect.arrayContaining([{ ask: 'A milk, please.', reply: 'Coming right up, love.', ends: true, when: [{ not: { has: 'glass-of-milk' } }], gives: [{ set: 'crows-marked', to: true }] }]),
  });
});

test('Changing what the story requires and gives', async ({ page }) => {
  // Requirement: Changing what the story requires and gives (scenes spec, "Dev mode"). Asking for the
  // milk is the game's own button, not a written option: what it takes and gives is the bartender's
  // trigger, shown under it and changed where the game stores it (Alex's report of 2026-12-22).
  // Without the bartender's own words for ordering it, the order is one of the game's buttons.
  await annie(page, (files) => {
    delete files['content/characters.json'].characters.find((c: Json) => c.id === 'bartender').triggers.find((t: Json) => t.id === 'serve-milk').ask;
    delete files['content/conversations/bartender-offline.json'];
    files['manifest.json'].files = files['manifest.json'].files.filter((f: string) => f !== 'content/conversations/bartender-offline.json');
  });
  const saved: { path: string; body: Json }[] = [];
  await page.route('https://annie.interstellarai.net/api/projects/p1/game/{rules,chats/*,lines}', async (route) => {
    const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type' };
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    saved.push({ path: route.request().url().split('/game/')[1]!, body: route.request().postDataJSON() });
    return route.fulfill({ headers, json: { ok: true } });
  });
  await page.addInitScript(() => localStorage.setItem('punland.characterAi', 'offline'));
  await page.goto(`/#annie=p1&token=${TOKEN}&act=1&room=pub&talk=bartender`);
  await conversation(page).getByRole('button', { name: asPattern(`Ask for: ${itemText('glass-of-milk')}`) }).click();
  await expect(conversation(page)).toContainText('The conversation is over.');
  await conversation(page).getByRole('button', { name: 'Edit chat' }).click();
  const editor = page.getByRole('dialog', { name: /^Edit chat with/ });
  // What he asked and what he was told: the character said nothing before it.
  await expect(editor.getByRole('textbox')).toHaveCount(2);
  await expect(editor).toContainText('It closes the conversation');
  const gives = editor.getByRole('region', { name: /^Gives: Could I have/ });
  await expect(gives.getByRole('combobox', { name: 'Gives: which' }).first()).toHaveValue('glass-of-milk');
  const requires = editor.getByRole('region', { name: /^Requires: Could I have/ });
  await expect(requires.getByRole('combobox', { name: 'Condition', exact: true }).first()).toHaveValue('not:flag');
  await requires.getByRole('button', { name: 'And…' }).click();
  await requires.getByRole('combobox', { name: 'Condition', exact: true }).last().selectOption('stat');
  await requires.getByRole('combobox', { name: 'Condition: which' }).last().selectOption('money');
  await editor.getByRole('button', { name: 'Save to Annie' }).click();
  await expect(editor.getByRole('spinbutton', { name: /How much/ })).toBeFocused();
  await editor.getByRole('spinbutton', { name: /How much/ }).fill('2');
  await editor.screenshot({ path: '/tmp/punland-chat-editor-rules.png' });
  await editor.getByText(/^What the story does in chats with/).click();
  await editor.locator('.chat-editor-story li summary').first().click();
  await editor.locator('.chat-editor-story').scrollIntoViewIfNeeded();
  await page.screenshot({ path: '/tmp/punland-chat-editor-story.png' });
  await editor.getByRole('button', { name: 'Save to Annie' }).click();
  await expect(editor.getByRole('status')).toHaveText('Saved to Annie.');
  const rules = saved.filter((s) => s.path === 'rules');
  expect(rules).toHaveLength(1);
  const [edit] = rules[0]!.body.edits;
  expect(edit).toMatchObject({ kind: 'character', id: 'bartender', path: ['triggers', { id: 'serve-milk' }, 'when'] });
  expect(edit.now).toEqual([...edit.was, { stat: 'money', atLeast: 2 }]);
});

test('A written reply closes the conversation', async ({ page }) => {
  // Requirement: Character AI setting (dialogue spec). Offline, a written reply that `ends` the
  // conversation is said in place of the game's own answer, and only Leave remains.
  const ask = goalAsk('ask-around');
  const reply = 'The Three Crows. Pub up the road. You turn left... no, right... oh drat. Here, hand me a map.';
  await annie(page, (files) => {
    files['manifest.json'].files = [...new Set([...files['manifest.json'].files, 'content/chats.json'])].filter(
      (f: string) => f !== 'content/conversations/cop-offline.json',
    );
    delete files['content/conversations/cop-offline.json'];
    // Kept as the editor keeps it: in the stage that holds once the cat has had the answer.
    files['content/chats.json'] = {
      chats: { cop: [{ id: 'brief-2', when: [{ known: 'crows-named' }], opening: 'You again.', topics: [{ ask, reply, ends: true }] }] },
    };
  });
  await page.addInitScript(() => localStorage.setItem('punland.characterAi', 'offline'));
  await page.goto(`/#annie=p1&token=${TOKEN}&act=star&room=coach-station&talk=cop`);
  await conversation(page).getByRole('button', { name: ask }).click();
  await expect(conversation(page)).toContainText(reply);
  await expect(conversation(page)).toContainText('The conversation is over.');
  await expect(conversation(page).locator('.dialogue-options button')).toHaveCount(0);
  // The drawer keeps its height (dialogue spec, "The drawer stays until Leave"), the line in sight in it.
  const drawer = (await conversation(page).boundingBox())!;
  expect(drawer.height).toBeGreaterThan(page.viewportSize()!.height / 2);
  const card = (await conversation(page).locator('.dialogue-talk').boundingBox())!;
  const line = (await conversation(page).locator('.dialogue-line').boundingBox())!;
  expect(card.height).toBeGreaterThanOrEqual(line.height);
  await page.screenshot({ path: '/tmp/punland-chat-closed.png' });
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(conversation(page)).toBeHidden();
});

test('Fixing a cutscene line in dev mode', async ({ page }) => {
  // Requirement: Fixing a chat (scenes spec, "Dev mode"). In a cutscene's exchange, "Edit chat"
  // lists its lines too; "Save to Annie" fixes each changed line where the game stores it.
  await annie(page, (files) => {
    const bartender = files['content/rooms/pub.json'].hotspots.find((h: Json) => h.id === 'bartender');
    bartender.interactions.unshift({ verb: 'talk', effects: [{ chat: 'bartender' }, { say: 'Evening, kid. Busy night.', by: 'bartender' }] });
  });
  const fixed: Json[] = [];
  await page.route('https://annie.interstellarai.net/api/projects/p1/game/lines', async (route) => {
    const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type' };
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    fixed.push(route.request().postDataJSON());
    return route.fulfill({ headers, json: { ok: true, changed: 1 } });
  });
  await page.goto(`/#annie=p1&token=${TOKEN}&room=pub`);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
  await talkTo(page, content.bartender);
  await expect(conversation(page)).toContainText('Evening, kid. Busy night.');
  await conversation(page).getByRole('button', { name: 'Edit chat' }).click();
  const editor = page.getByRole('dialog', { name: /^Edit chat with/ });
  await expect(editor.getByRole('combobox')).toBeHidden();
  const box = editor.getByRole('textbox').last();
  await expect(box).toHaveValue('Evening, kid. Busy night.');
  await box.fill('Evening, kid. Quiet night.');
  await editor.getByRole('button', { name: 'Save to Annie' }).click();
  await expect(editor.getByRole('status')).toHaveText('Saved to Annie.');
  expect(fixed).toEqual([{ was: 'Evening, kid. Busy night.', text: 'Evening, kid. Quiet night.' }]);
});

test('Fixing a line said on picking something up', async ({ page }) => {
  // Requirement: Fixing a spoken line (scenes spec, "Dev mode"). The dev column logs the lines
  // said in the room, those before dev mode was turned on too; Edit fixes one where Annie stores it.
  await annie(page, (files) => {
    delete files['content/rooms/coach-station.json'].onStart;
  });
  const fixed: Json[] = [];
  await page.route('https://annie.interstellarai.net/api/projects/p1/game/lines', async (route) => {
    const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type' };
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    fixed.push(route.request().postDataJSON());
    return route.fulfill({ headers, json: { ok: true, changed: 1 } });
  });
  await page.goto(`/#annie=p1&token=${TOKEN}&room=coach-station`);
  await expect(game(page)).toHaveAttribute('data-scene', 'coach-station');
  const mapPickupLine = lineAt(hotspotIn('coach-station', 'map-stand'), 0);
  await page.getByRole('button', { name: content.mapStand }).first().press('Enter');
  await expect(page.locator('.speech')).toContainText(mapPickupLine, { timeout: 20_000 });
  await page.getByRole('button', { name: 'Dev mode: off' }).click();
  await page.getByRole('tab', { name: 'Lines' }).click();
  const log = page.getByRole('region', { name: 'Dev: lines' });
  await log.getByRole('button', { name: asPattern(`Edit line: ${mapPickupLine}`) }).click();
  const box = log.getByRole('textbox');
  const was = await box.inputValue();
  await box.fill('Free map? In Punland, everything costs something.');
  await page.screenshot({ path: '/tmp/punland-lines-edit.png' });
  await log.getByRole('button', { name: 'Save to Annie' }).click();
  await expect(log.getByRole('status')).toHaveText('Saved to Annie.');
  await expect(log).toContainText('Free map? In Punland, everything costs something.');
  await page.screenshot({ path: '/tmp/punland-lines-saved.png' });
  expect(fixed).toEqual([{ was, text: 'Free map? In Punland, everything costs something.' }]);
});

test.skip('Fixing a chat that is over', async ({ page }) => {
  // Character AI removed: this test drove the chat editor via stubbed /dialogue/turn responses.
  // Requirement: Fixing a finished chat (scenes spec, "Dev mode"). The dev column lists a chat once
  // it is over; its "Edit chat" opens the same editor, which keeps it in Annie.
  await annie(page);
  await stubDialogue(page, (body) =>
    body.reply === null
      ? { line: 'What can I get you?', options: [{ text: 'A milk, please.' }], ended: false }
      : { line: 'Coming right up.', options: [], ended: false },
  );
  const saved: Json[] = [];
  await page.route('https://annie.interstellarai.net/api/projects/p1/game/chats/bartender', async (route) => {
    const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'Authorization, Content-Type' };
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    saved.push(route.request().postDataJSON());
    return route.fulfill({ headers, json: { ok: true } });
  });
  await page.goto(`/#annie=p1&token=${TOKEN}&room=pub&talk=bartender`);
  await conversation(page).getByRole('button', { name: /A milk, please/ }).click();
  await expect(conversation(page)).toContainText('Coming right up.');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(conversation(page)).toBeHidden();
  await page.getByRole('button', { name: 'Dev mode: off' }).click();
  await page.getByRole('tab', { name: 'Lines' }).click();
  const log = page.getByRole('region', { name: 'Dev: lines' });
  await expect(log).toContainText('What can I get you? (and 2 more lines)');
  await log.getByRole('button', { name: /^Edit chat/ }).click();
  const editor = page.getByRole('dialog', { name: /^Edit chat with/ });
  await editor.getByRole('textbox').nth(2).fill('Coming right up, love.');
  await page.screenshot({ path: '/tmp/punland-past-chat.png' });
  await editor.getByRole('button', { name: 'Save to Annie' }).click();
  await expect(editor.getByRole('status')).toHaveText('Saved to Annie.');
  expect(saved[0]!.stage.topics).toEqual(expect.arrayContaining([{ ask: 'A milk, please.', reply: 'Coming right up, love.' }]));
});
