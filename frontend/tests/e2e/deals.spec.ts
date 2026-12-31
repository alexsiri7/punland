import type { Page } from '@playwright/test';
import { knowledgeActsFor, type Character, type Knowledge } from '../../src/domain';
import { expect, test } from './fixtures';
import {
  asPattern,
  bundleUrl,
  clickHotspot,
  conversation,
  expectReached,
  game,
  instrumentText,
  itemNamed,
  itemNoUse,
  itemText,
  seedSave,
  serveBundle,
  skipLines,
  stubDialogue,
  tuneStoryBundle,
  useItemOn,
  type Bundle,
} from './play';

// Acceptance tests for deals (#545, #546, #552) and multi-fire (#536):
// - Up to 3 fires per reply in order with one line shown (#536);
// - Deals in play: model reveal + Show, offline Ask + Show, model give, offline Say (#546);
// - Worked RECRUIT deal fixture for Elvis Parsley in the tune-story test bundle, playable without
//   the AI (no-AI path: "Ask to join: on guitar / bass / vocals") and with stubbed AI (#552).

test.use({ actionTimeout: 15_000 });

type Json = Record<string, any>;

const OPTIONS = ['Okay.', 'Tell me more.', 'See you.'].map((text) => ({ text }));
const withoutTheModel = (line: string, reason: 'unavailable' | 'turns' | 'budget') => () => ({
  line,
  options: [],
  ended: true,
  reason,
});

function sheetKnowledgeFor(character: Json, knowledgeList: Json[]): Json[] {
  return knowledgeList.flatMap((k) => {
    if (!Array.isArray(k.answers) || k.answers.length === 0) return [];
    const holdsSpread = Array.isArray(k.spread?.among) && k.spread.among.includes(character.id);
    const acts = knowledgeActsFor(character as Character, k as Knowledge, holdsSpread);
    if (acts === undefined) return [];
    return [
      {
        id: k.id,
        answers: k.answers,
        fact: k.fact,
        line: k.line,
        ...(acts.length > 0 && { acts: [...acts] }),
        ...(holdsSpread && { spread: true }),
      },
    ];
  });
}

/**
 * Tune Story test bundle augmented with:
 * - Elvis Parsley (real 3D model `character/elvis-parsley`) in the pub with a RECRUIT `join` deal
 *   (`choose: { from: 'plays' }`, `repeat: true`) and instruments in `content/instruments.json`;
 * - Russell Caw's `vouch` deal (engine-judged, reveal + show) + `crows-rules` reveal deal;
 * - Mayor's `rosette` deal (model-judged, say).
 */
function dealsTuneStoryBundle(): Bundle {
  const bundle = tuneStoryBundle();
  const json = bundle.json as Record<string, Json>;

  // The story's own instruments, and the three this fixture's Elvis plays.
  const instruments = (json['content/instruments.json']?.instruments ?? []) as Json[];
  for (const added of [
    { id: 'guitar', name: 'Guitar', clip: 'strum' },
    { id: 'bass', name: 'Bass', clip: 'bass' },
    { id: 'vocals', name: 'Vocals', clip: 'sing' },
  ]) {
    if (!instruments.some((i) => i.id === added.id)) instruments.push(added);
  }
  json['content/instruments.json'] = { instruments };

  // This fixture's Elvis Parsley, in place of the story's own, and none of the story's watches
  // that put him in the band on an instrument this one doesn't play.
  const watches = json['content/watches.json'];
  if (watches) watches.watches = (watches.watches as Json[]).filter((w) => !JSON.stringify(w).includes('elvis-parsley'));
  json['content/characters.json'].characters = (json['content/characters.json'].characters as Json[]).filter(
    (c) => c.id !== 'elvis-parsley',
  );
  const characters = json['content/characters.json'].characters as Json[];
  const elvis = {
    id: 'elvis-parsley',
    name: 'Elvis Parsley',
    model: 'character/elvis-parsley',
    plays: [
      { instrument: 'guitar', skill: 4, raises: [{ stat: 'followers', by: 20 }] },
      { instrument: 'bass', skill: 3, raises: [{ stat: 'followers', by: 15 }] },
      { instrument: 'vocals', skill: 5, raises: [{ stat: 'followers', by: 30 }] },
    ],
    deals: [
      {
        id: 'join',
        asks: 'a real name on the High Street before joining a band',
        requires: [{ stat: 'followers', atLeast: 400 }, { not: { inBand: 'elvis-parsley' } }],
        notYet: [{ text: 'Come back when folk on the High Street know your name.' }],
        judge: 'model',
        say: 'Join my band!',
        choose: { from: 'plays' },
        repeat: true,
        gives: {
          effects: [{ join: 'elvis-parsley', as: '$choice' }],
          line: 'All right, kid — count me in!',
        },
        done: "You're already in the cat's band.",
      },
    ],
  };
  characters.push(elvis);

  // Add a fixture character with `vouch` (engine+reveal+show) and `rosette` (model+say) in the pub.
  const dealCrow = {
    id: 'deal-crow',
    name: 'Deal Crow',
    model: 'character/crow',
    deals: [
      {
        id: 'rules',
        reaches: 'meet-crows',
        when: [{ act: '1' }],
        asks: 'to hear how the stage works round here',
        reveal: {
          effects: [{ reachGoal: 'meet-crows' }],
          line: 'All three crows must agree before anyone plays here.',
        },
        judge: 'model',
        say: 'Tell me the rules.',
        gives: { effects: [{ reachGoal: 'meet-crows' }], line: 'Three yeses, kid.' },
        done: 'You explained the rules.',
      },
      {
        id: 'vouch',
        reaches: 'lives-here',
        when: [{ act: '1' }],
        asks: 'proof you live here: a working instrument on your back',
        reveal: {
          effects: [{ addGoal: 'lives-here' }],
          line: 'Show me proof you live here, then we talk.',
        },
        requires: [{ has: 'guitar' }],
        notYet: [{ text: 'Not yet: bring proper proof.' }],
        judge: 'engine',
        show: ['guitar'],
        gives: {
          effects: [{ reachGoal: 'lives-here' }],
          line: "Fine. I'll vouch for you.",
        },
        done: 'You vouched for him.',
      },
      {
        id: 'rosette',
        when: [{ act: '1' }],
        asks: 'to know you mean to stay for good',
        judge: 'model',
        say: "I'm staying in Punland for good.",
        gives: {
          effects: [{ give: 'mane-string' }],
          line: 'Then take this token of my trust.',
        },
        done: 'You gave him your trust.',
      },
    ],
  };
  characters.push(dealCrow);

  const knowledgeList = (json['content/knowledge.json']?.knowledge ?? []) as Json[];
  json['characters/elvis-parsley.json'] = {
    name: 'Elvis Parsley',
    sheet: 'You are Elvis Parsley, a rock-and-roll herb.',
    canned: 'Not big enough yet, kid.',
    knowledge: sheetKnowledgeFor(elvis, knowledgeList),
  };

  json['characters/deal-crow.json'] = {
    name: 'Deal Crow',
    sheet: 'You are Deal Crow.',
    canned: 'Prove yourself first.',
    knowledge: sheetKnowledgeFor(dealCrow, knowledgeList),
  };

  const pub = json['content/rooms/pub.json'];
  pub.hotspots = (pub.hotspots as Json[]).filter((h) => h.id !== 'elvis-parsley' && h.target?.entity !== 'elvis-parsley');
  pub.hotspots.push(
    {
      id: 'elvis-parsley',
      name: 'Elvis Parsley',
      verb: 'Talk to',
      target: { entity: 'elvis-parsley', at: { x: 2.8, z: -0.6 } },
      walkTo: { x: 2.2, z: -0.6 },
      interactions: [{ verb: 'talk', effects: [{ talk: 'elvis-parsley' }] }],
    },
    {
      id: 'deal-crow',
      name: 'Deal Crow',
      verb: 'Talk to',
      target: { entity: 'deal-crow', at: { x: -2.8, z: -1.4 } },
      walkTo: { x: -2.2, z: -1.4 },
      interactions: [{ verb: 'talk', effects: [{ talk: 'deal-crow' }] }],
    },
  );

  bundle.manifest = {
    ...bundle.manifest,
    game: 'deals-test',
    name: 'Deals Test',
    files: Object.keys(json).sort(),
  };
  return bundle;
}

async function openPubBundle(
  page: Page,
  opts: { followers?: number; items?: string[]; goals?: string[]; addedGoals?: string[] } = {},
): Promise<void> {
  const bundle = dealsTuneStoryBundle();
  await serveBundle(page, 'deals-test', bundle);
  await seedSave(page, {
    gameId: 'deals-test',
    room: 'pub',
    act: '1',
    goals: opts.goals ?? ['arrival', 'go-crows'],
    addedGoals: opts.addedGoals ?? ['become-star', 'go-crows', 'play-crows', 'convince-russell'],
    stats: { followers: opts.followers ?? 0, musicians: 0, practice: 0, instruments: 1 },
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true },
    inventory: { items: opts.items ?? ['guitar', 'map'], pickedUp: ['map'] },
  });
  await page.goto(bundleUrl('deals-test'));
  await page.getByRole('button', { name: 'Continue' }).click({ timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-scene', 'pub', { timeout: 30_000 });
}

async function say(page: Page, text: string): Promise<void> {
  await conversation(page).getByRole('textbox').fill(text);
  await conversation(page).getByRole('textbox').press('Enter');
}

test('Elvis Parsley RECRUIT deal shows notYet offline before ready and works offline once ready', async ({ page }) => {
  // Requirement: Deals with a choice (#552) + no-AI notYet line while stated.
  test.setTimeout(120_000);
  await stubDialogue(page, () => ({
    line: 'Busy tuning up, kid.',
    options: [],
    ended: true,
    reason: 'unavailable',
  }));
  // Below follower threshold: Elvis shows his holding notYet text rather than only the canned line.
  await openPubBundle(page, { followers: 100 });
  await clickHotspot(page, /elvis parsley/i);
  await expect(conversation(page)).toHaveAccessibleName(/elvis parsley/i);
  await expect(conversation(page)).toContainText('Come back when folk on the High Street know your name.');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();

  // At/above follower threshold: offers "Ask to join: on guitar / <bass> / <vocals>".
  const bassName = instrumentText('bass');
  const vocalsName = instrumentText('vocals');
  await openPubBundle(page, { followers: 450 });
  await clickHotspot(page, /elvis parsley/i);
  await expect(conversation(page)).toHaveAccessibleName(/elvis parsley/i);
  await expect(conversation(page).getByRole('button', { name: /Ask to join: on guitar/i })).toBeVisible();
  await expect(conversation(page).getByRole('button', { name: asPattern(`Ask to join: on ${bassName}`) })).toBeVisible();
  await expect(conversation(page).getByRole('button', { name: asPattern(`Ask to join: on ${vocalsName}`) })).toBeVisible();

  await conversation(page).getByRole('button', { name: asPattern(`Ask to join: on ${bassName}`) }).click();
  await expect(game(page)).toHaveAttribute('data-say', /count me in/i, { timeout: 15_000 });
  await skipLines(page);

  // Band list in the Goals panel shows Elvis on bass.
  const goalsPanel = page.getByRole('list', { name: 'Band' });
  await expect(goalsPanel).toContainText(asPattern(`Elvis Parsley on ${bassName}`));
});

test('Elvis Parsley RECRUIT deal works with stubbed AI choosing an instrument', async ({ page }) => {
  // Requirement: Deals with a choice (#552). Worked musician RECRUIT deal with stubbed AI
  // returning `fired: ['give:join']` and `choices: { 'give:join': 'vocals' }`.
  test.setTimeout(90_000);
  await stubDialogue(page, (body) => {
    if (body.reply === null) return { line: '', options: OPTIONS, ended: false };
    return {
      line: 'Vocals? All right, kid — count me in!',
      options: OPTIONS,
      ended: false,
      fired: ['give:join'],
      choices: { 'give:join': 'vocals' },
    };
  });
  await openPubBundle(page, { followers: 450 });

  await clickHotspot(page, /elvis parsley/i);
  await expect(conversation(page)).toHaveAccessibleName(/elvis parsley/i);
  await say(page, 'Will you sing for my band?');
  await expect(conversation(page)).toContainText('Vocals? All right, kid — count me in!');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();

  await expect(page.getByRole('list', { name: 'Band' })).toContainText(asPattern(`Elvis Parsley on ${instrumentText('vocals')}`));
});

test('Multi-fire (#536) and deals in play (#546): model reveal+give, Show, offline Ask/Show/Say', async ({ page }) => {
  // Requirement: Up to 3 fires per reply in order (#536) + Deals in play (#546).
  test.setTimeout(120_000);
  await stubDialogue(page, (body) => {
    if (body.reply === null) return { line: '', options: OPTIONS, ended: false };
    return {
      line: 'Three yeses to play, prove you live here, and here is my trust.',
      options: OPTIONS,
      ended: false,
      fired: ['give:rules', 'reveal:vouch', 'give:rosette'],
    };
  });
  await openPubBundle(page, { items: ['guitar', 'map'] });

  // Stubbed AI fires 3 actions in one reply: give:rules + reveal:vouch + give:rosette.
  await clickHotspot(page, /deal crow/i);
  await expect(conversation(page)).toHaveAccessibleName(/deal crow/i);
  await say(page, 'Can I play here? I am staying for good.');
  await expect(conversation(page)).toContainText('Three yeses to play');
  await expectReached(page, 'meet-crows');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();

  // Now vouch is ready: using the guitar on Deal Crow gives the engine-judged deal deterministically.
  await useItemOn(page, itemNamed('guitar'), /deal crow/i);
  await expect(game(page)).toHaveAttribute('data-say', /vouch for you/i, { timeout: 15_000 });
  await expectReached(page, 'lives-here');
});

test('Deals in play (#546) offline Ask -> Show and Say faces without the AI', async ({ page }) => {
  // Requirement: Deals in play (#546). Offline Ask reveals vouch, offline Show gives it, offline Say gives rosette.
  test.setTimeout(120_000);
  await stubDialogue(page, () => ({
    line: 'Prove yourself first.',
    options: [],
    ended: true,
    reason: 'unavailable',
  }));
  await openPubBundle(page, { items: ['guitar', 'map'], goals: ['arrival', 'go-crows', 'meet-crows'] });

  // First talk offline: offers Ask (for unrevealed vouch) and Say (for ready model deal rosette).
  await clickHotspot(page, /deal crow/i);
  await expect(conversation(page).getByRole('button', { name: /What would it take\?/i })).toBeVisible();
  await expect(
    conversation(page).getByRole('button', { name: /I'm staying in Punland for good\./i }),
  ).toBeVisible();

  await conversation(page).getByRole('button', { name: /What would it take\?/i }).click();
  await expect(game(page)).toHaveAttribute('data-say', /Show me proof/i, { timeout: 15_000 });
  await skipLines(page);

  // Second talk offline: vouch is now ready -> offers Show: <guitar>.
  const showGuitar = asPattern(`Show: ${itemText('guitar')}`);
  await clickHotspot(page, /deal crow/i);
  await expect(conversation(page).getByRole('button', { name: showGuitar })).toBeVisible();
  await conversation(page).getByRole('button', { name: showGuitar }).click();
  await expect(game(page)).toHaveAttribute('data-say', /vouch for you/i, { timeout: 15_000 });
  await expectReached(page, 'lives-here');
});

test('Show mid-chat completes an engine show-deal with the AI stubbed', async ({ page }) => {
  // Requirement: Showing a character an item + Deals in play (#535 + #546).
  // Mid-chat Show -> unrelated item gets an in-character reaction and no fire; Show -> Guitar
  // completes the ready engine show-deal deterministically even though the stub never returns
  // `fired`, telling the model what was shown (`showing` + `fired: 'give:vouch'`).
  test.setTimeout(120_000);
  const mapName = itemText('map');
  const guitarName = itemText('guitar');
  const asked: { reply: string | null; showing?: string; fired?: string }[] = [];
  await stubDialogue(page, (body) => {
    asked.push({
      reply: body.reply,
      ...(body.showing !== undefined && { showing: body.showing }),
      ...(body.fired !== undefined && { fired: body.fired }),
    });
    if (body.reply === null && !body.showing) return { line: '', options: OPTIONS, ended: false };
    if (body.reply === 'What would it take?') {
      return {
        line: 'Show me proof you live here, then we talk.',
        options: OPTIONS,
        ended: false,
        fired: ['reveal:vouch'],
      };
    }
    if (body.showing === mapName) {
      return { line: 'A map will not prove you belong here.', options: OPTIONS, ended: false };
    }
    if (body.showing === guitarName) {
      return { line: 'A real working guitar! Consider yourself vouched for.', options: OPTIONS, ended: false };
    }
    return { line: 'Prove yourself first.', options: OPTIONS, ended: false };
  });
  await openPubBundle(page, { items: ['guitar', 'map'], goals: ['arrival', 'go-crows', 'meet-crows'] });

  await clickHotspot(page, /deal crow/i);
  await expect(conversation(page)).toHaveAccessibleName(/deal crow/i);
  await say(page, 'What would it take?');
  await expect(conversation(page)).toContainText('Show me proof you live here');

  // Show an unrelated item mid-chat: in-character reaction, deal does not complete.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: mapName }).click();
  await expect(conversation(page)).toContainText('A map will not prove you belong here.');
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )lives-here( |$)/);
  expect(asked.at(-1)).toEqual({ reply: null, showing: mapName });

  // Show the guitar mid-chat: completes the engine show-deal deterministically, notifies the model.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: guitarName }).click();
  await expect(conversation(page)).toContainText('Consider yourself vouched for.');
  await expectReached(page, 'lives-here');
  expect(asked.at(-1)).toEqual({ reply: null, showing: guitarName, fired: 'give:vouch' });
});

test('Show mid-chat completes an engine show-deal with the AI off', async ({ page }) => {
  // Requirement: Showing a character an item + Deals in play without the AI (#535 + #546).
  // With the AI off, mid-chat Show -> Map plays its noUse line and keeps chatting; Show -> Guitar
  // completes the ready engine show-deal and reacts in the panel with the deal's gives.line.
  test.setTimeout(120_000);
  await stubDialogue(page, withoutTheModel('Prove yourself first.', 'turns'));
  await openPubBundle(page, { items: ['guitar', 'map'], goals: ['arrival', 'go-crows', 'meet-crows'] });

  // First reveal vouch offline so it becomes ready.
  await clickHotspot(page, /deal crow/i);
  await expect(conversation(page).getByRole('button', { name: /What would it take\?/i })).toBeVisible();
  await conversation(page).getByRole('button', { name: /What would it take\?/i }).click();
  await expect(game(page)).toHaveAttribute('data-say', /Show me proof/i, { timeout: 15_000 });
  await skipLines(page);

  // Re-open talk offline: use the mid-chat Show button.
  await clickHotspot(page, /deal crow/i);
  await expect(conversation(page)).toHaveAccessibleName(/deal crow/i);

  // Showing an unrelated item says Map's noUse line and keeps the chat open.
  const mapName = itemText('map');
  const guitarName = itemText('guitar');
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: mapName }).click();
  await expect(conversation(page)).toContainText(itemNoUse('map'));
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )lives-here( |$)/);
  await expect(conversation(page).getByRole('button', { name: 'Show', exact: true })).toBeVisible();

  // Showing Guitar via the mid-chat Show button completes vouch and plays its gives.line in the panel.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: guitarName }).click();
  await expect(conversation(page)).toContainText("Fine. I'll vouch for you.");
  await expectReached(page, 'lives-here');
});
