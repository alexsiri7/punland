import type { Page } from '@playwright/test';
import { expect, test, SAVE_KEY } from './fixtures';
import {
  arrive,
  bundleUrl,
  clickHotspot,
  clickItem,
  content,
  continueGame,
  conversation,
  enterPub,
  game,
  expectReached,
  goal,
  goalNamed,
  hotspot,
  inventory,
  inventoryItem,
  lighthouse,
  newGame,
  playerPosition,
  type Save,
  seedSave,
  serveBundle,
  skipCrowsExplaining,
  talkTo,
  skipLines,
  startOutsidePub,
  stats,
  stubDialogue,
  stubSaves,
  toHighStreet,
  toMusicShop,
  toOutsidePub,
  travel,
  useItemOn,
  worlds,
} from './play';

// Acceptance tests for openspec/specs/progress/spec.md.

test.use({ actionTimeout: 5_000 });

const STATS = content.newStats;

/** Chats with the bartender until she sets off `trigger` (dialogue spec, "Objectives and triggers"), then leaves. */
async function fireBartenderTrigger(page: Page, trigger: string): Promise<void> {
  await stubDialogue(page, (body) => ({
    line: body.reply ? 'Fine, you win.' : '',
    options: [{ text: 'Go on.' }],
    ended: false,
    ...(body.reply ? { fired: trigger } : {}),
  }));
  await clickHotspot(page, content.bartender);
  // The walk round to the bar in the 27 m pub, and the close-up, before the conversation opens.
  await conversation(page).getByRole('button', { name: 'Go on.' }).click({ timeout: 20_000 });
  await expect(conversation(page)).toContainText('Fine, you win.');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
}

async function statValues(page: Page): Promise<string[]> {
  return stats(page).getByRole('listitem').allTextContents();
}

/** The saves the backend has been sent, read back. */
function backendSaves(saves: Map<string, string>): { room?: string; inventory?: { items?: string[] } }[] {
  return [...saves.values()].filter((save) => save.length > 0).map((save) => JSON.parse(save));
}

test('Closing and coming back', async ({ page, context }) => {
  // Requirement: Autosave. Progress is saved automatically, without signing up.
  const saves = new Map<string, string>();
  test.slow();
  await stubSaves(page, saves);
  await newGame(page);
  await toOutsidePub(page);
  await enterPub(page);
  // The backend gets at most one save every few seconds (the latest of a burst): wait for the one
  // made in the pub, not an earlier one.
  await expect.poll(() => backendSaves(saves).some((save) => content.pubInterior.test(save.room ?? ''))).toBe(true);
  await page.close();

  const again = await context.newPage();
  await again.route('https://punland-api.interstellarai.net/**', (route) => route.fulfill({ json: { status: 'ok' } }));
  await stubSaves(again, saves);
  await continueGame(again);
  await expect(game(again)).toHaveAttribute('data-scene', content.pubInterior);
});

test('Continue keeps the inventory', async ({ page, context }) => {
  // Requirement: Autosave (inventory, #10). What the cat picked up is still carried, and
  // gone from its room, after closing the browser and coming back.
  const saves = new Map<string, string>();
  test.slow();
  await stubSaves(page, saves);
  await newGame(page);
  await toOutsidePub(page);
  await toMusicShop(page);
  await clickHotspot(page, content.lessonFlyer);
  await expect(inventoryItem(page, content.lessonFlyer)).toBeAttached();
  // The save that carries the flyer, not one from the walk to it (which names it too): the backend
  // gets at most one save every few seconds, the latest of a burst.
  await expect.poll(() => backendSaves(saves).some((save) => save.inventory?.items?.includes('lesson-flyer'))).toBe(true);
  await page.close();

  const again = await context.newPage();
  await stubSaves(again, saves);
  await again.addInitScript((key) => localStorage.removeItem(key), SAVE_KEY);
  await continueGame(again);
  await expect(game(again)).toHaveAttribute('data-scene', content.musicShopRoom);
  await expect(inventoryItem(again, content.lessonFlyer)).toBeAttached();
  await expect(hotspot(again, content.lessonFlyer)).toHaveCount(0);
});

test('Continue drops what the content no longer has', async ({ page }) => {
  // Requirement: Story as content. A save from before a content change can name an item or a
  // room that is gone; Continue still resumes it, without them.
  const save = {
    version: 1,
    room: content.opening,
    savedAt: new Date().toISOString(),
    inventory: { items: ['broken-guitar', 'gone-item'], pickedUp: [] },
    journey: { left: { dream: { room: 'gone-room' } }, gathered: [] },
    // The dream is open, so its gone room can be left for its start.
    flags: { 'dream-open': true },
  };
  await stubSaves(page, new Map());
  await page.addInitScript(([key, value]) => localStorage.setItem(key, value), [SAVE_KEY, JSON.stringify(save)] as const);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
  await expect(inventoryItem(page, content.brokenGuitar)).toBeAttached();
  await expect(inventory(page).getByRole('listitem', { includeHidden: true })).toHaveCount(1);
  await worlds(page).getByRole('button', { name: 'Dream' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'dream');
});

test('A stat changes', async ({ page }) => {
  // Requirement: Career stats. Followers, musicians and money are tracked and shown. In Act 1,
  // the bartender hiring the cat after his kitchen trial changes them: his first wages, and fans.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: [...content.act1Goals.slice(0, 1), 'do-chores'],
    addedGoals: ['get-job', 'do-chores'],
    stats: STATS,
    flags: { 'talked-third-crow': true, 'job-offered': true, 'milk-served': true },
    inventory: { items: ['guitar'], pickedUp: [] },
  });
  await continueGame(page);
  // The money stat is shown by its name, Punds.
  for (const name of [/followers/i, /musicians/i, /punds/i]) {
    await expect(stats(page).getByRole('listitem').filter({ hasText: name })).toBeVisible();
  }
  const before = await statValues(page);
  await fireBartenderTrigger(page, 'hired');
  await expect.poll(() => statValues(page)).not.toEqual(before);
  const after = await statValues(page);

  await page.goto('/');
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect.poll(() => statValues(page)).toEqual(after);
});

test('Finishing an act', async ({ page }) => {
  // Requirement: Acts. Completing an act's goals starts the next act.
  // Requirement: Act 1: the first show, scenario "The first show": when all three crows have
  // agreed, the cat plays his first show at The Three Crows' Holding Pen, and Act 2 starts.
  test.slow();
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: content.act1Goals,
    addedGoals: content.act1Added,
    stats: STATS,
    inventory: { items: ['guitar', 'own-song'], pickedUp: [] },
    // The dog has already sung first: the Holding Pen's cutscene, which plays on walking in, is over.
    flags: { 'dog-sang-first': true, 'crows-agreed': true, 'crows-explained': true },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-act', '1');
  // The working guitar agrees last of the three crows, sending the cat down to the Holding Pen.
  await useItemOn(page, content.guitar, content.sherylCaw);
  await expect(game(page)).toHaveAttribute('data-scene', 'holding-pen', { timeout: 15_000 });
  // The cat takes the stage with his guitar and sings, the crowd cheering: skipped through.
  await useItemOn(page, content.ownSong, /^stage$/i);
  await expect(game(page)).toHaveAttribute('data-cue', 'on', { timeout: 15_000 });
  await skipLines(page);
  await expect(game(page)).toHaveAttribute('data-act', '2', { timeout: 30_000 });
});

test("Act 1's goals", async ({ page }) => {
  // Requirement: Act 1: the first show. After the Arrival, Act 1 shows the arrival, reached, and
  // becoming a star by going to The Three Crows. Walking in adds getting a slot to play there,
  // and talking to a crow the first time adds a goal per crow, each over its condition. There is
  // no open mic or late slot goal.
  test.slow();
  await arrive(page);
  const goals = page.getByRole('list', { name: 'Goals', includeHidden: true }).getByRole('checkbox', { includeHidden: true });
  // Reached goals fade from the panel; playing the first show waits for a slot to play.
  await expect(goal(page, goalNamed('arrival'))).toHaveCount(0);
  for (const id of ['become-star', 'go-crows']) await expect(goal(page, goalNamed(id))).not.toBeChecked();
  await expect(goal(page, goalNamed('first-show'))).toHaveCount(0);
  await expect(goals).toHaveCount(2);

  // Sheryl Caw tells him all three must agree (her trigger, the AI's judgement).
  await stubDialogue(page, (body) => ({
    line: 'Caw?',
    options: [],
    ended: false,
    ...(body.character === 'sheryl-caw' ? { fired: 'explained-rules' } : {}),
  }));
  await toOutsidePub(page);
  await enterPub(page);
  await expectReached(page, 'go-crows');
  await expect(goal(page, goalNamed('play-crows'))).not.toBeChecked();
  await expect(goal(page, goalNamed('go-crows'))).toHaveCount(0);
  await expect(goals).toHaveCount(3);
  await talkTo(page, content.sherylCaw);
  await skipCrowsExplaining(page);
  await expect(conversation(page)).toContainText('Caw?', { timeout: 15_000 });
  await expectReached(page, 'meet-crows');
  // The three crows' goals show. Sheryl Caw's own condition shows once she has seen the broken
  // guitar (dialogue spec, "Objectives and triggers"; tests/e2e/triggers.spec.ts), bringing it to
  // her once the guitar is fixed, and the other crows' conditions once each asks.
  for (const id of ['convince-sheryl', 'convince-edgar', 'convince-russell']) {
    await expect(goal(page, goalNamed(id))).not.toBeChecked();
  }
  for (const id of ['fix-guitar', 'working-guitar', 'own-song', 'lives-here', 'meet-crows']) {
    await expect(goal(page, goalNamed(id))).toHaveCount(0);
  }
  await expect(goals).toHaveCount(5);
  await expect(goal(page, /late slot|open mic/i)).toHaveCount(0);
});

test('A working guitar', async ({ page }) => {
  // Requirement: Act 1: the first show. The dog buys the last string at the music shop, its pack
  // gone from the rack; the cat leaves his broken guitar with Mr P. Ano, who needs a string; the
  // Mayor gives him her rosette, a hair from her mane braided through it; Mr P. Ano strings
  // the guitar with it, then hands it back for the chef's 20; shown the working guitar, the first crow agrees. Played without the AI,
  // each step by its trigger's item (dialogue spec, "Triggers without the AI").
  test.setTimeout(240_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  // The bartender's lead to the Mayor (needing Russell Caw met first) and the three crows'
  // leave to go back out the pub door are prerequisites of their own puzzles, not this one.
  await seedSave(page, {
    room: content.highStreet,
    act: '1',
    goals: [],
    stats: STATS,
    flags: {
      'crows-marked': true,
      'mayor-lead': true,
      'talked-sheryl-caw': true,
      'talked-second-crow': true,
      'talked-third-crow': true,
    },
    // The 20 the chef gave for the ingredients, which pays for the repair.
    inventory: { items: ['broken-guitar', 'map', 'ingredient-money'], pickedUp: ['map'] },
    // Come by the map, as play does: the High Street's pin is on it once he has been outside the pub.
    visited: ['coach-station', 'opening', 'high-street'],
  });
  await continueGame(page);
  await clickHotspot(page, content.musicShop);
  await expect(game(page)).toHaveAttribute('data-scene', 'music-shop');
  // Walking in plays the shop's cutscene: the dog buys the last string, off the rack. Clicks wait for it.
  await expect(hotspot(page, content.lastString)).toBeAttached();
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 40_000 });
  await expect(hotspot(page, content.lastString)).toHaveCount(0);
  // The broken guitar left with Mr P. Ano: he'll mend it, but it needs a string. A ticket for it.
  await useItemOn(page, content.brokenGuitar, content.shopOwner);
  await expect(game(page)).toHaveAttribute('data-say', /here's your ticket/i, { timeout: 15_000 });
  await skipLines(page);
  await expect(inventoryItem(page, content.repairTicket)).toBeAttached();
  await expect(inventoryItem(page, content.brokenGuitar)).toHaveCount(0);
  await clickHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet);
  // The Mayor's office is on the map, once the bartender has let her slip.
  await travel(page, content.places.mayorsOffice, 'mayors-office');
  await useItemOn(page, content.repairTicket, content.mayor);
  // She gives her rosette of approval, a hair from her mane braided through it; untied, the hair comes free.
  await expect(game(page)).toHaveAttribute('data-say', /rosette of approval/i, { timeout: 15_000 });
  await skipLines(page);
  await clickItem(page, /^mayor's rosette$/i);
  await expect(inventoryItem(page, content.maneString)).toBeAttached({ timeout: 20_000 });
  await skipLines(page);
  // The Mayor's door out opens the map (scenes spec, "The Mayor's office, by the map"): to the High Street.
  await clickHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 15_000 });
  await clickHotspot(page, content.places.highStreet);
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet, { timeout: 15_000 });
  await clickHotspot(page, content.musicShop);
  await expect(game(page)).toHaveAttribute('data-scene', 'music-shop');
  // Her hair handed to Mr P. Ano: he strings the guitar with it, and wants his 20.
  await useItemOn(page, content.maneString, content.shopOwner);
  await expect(game(page)).toHaveAttribute('data-say', /strung and in tune/i, { timeout: 15_000 });
  await skipLines(page);
  await expect(inventoryItem(page, content.maneString)).toHaveCount(0);
  await useItemOn(page, /^twenty punds$/i, content.shopOwner);
  await expect(inventoryItem(page, content.guitar)).toBeAttached({ timeout: 15_000 });
  await expect(inventoryItem(page, content.repairTicket)).toHaveCount(0);
  await expectReached(page, 'fix-guitar');
  await expect(goal(page, goalNamed('working-guitar'))).not.toBeChecked();
  await skipLines(page);
  await clickHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet);
  await travel(page, content.places.pub, content.opening);
  await enterPub(page);
  await useItemOn(page, content.guitar, content.sherylCaw);
  // Both of Sheryl Caw's conditions are met: her goal is reached, folding them away.
  await expectReached(page, 'convince-sheryl');
});

test('A song of his own', async ({ page }) => {
  // Requirement: Act 1: the first show. The Song Master teaches the cat his song and gives him
  // a copy; playing it to Edgar Allan Caw as the cat's own wins the second crow's goal.
  // The longest walk in the suite (High Street, music shop, flat, the dream, the map, the pub): about
  // 3 minutes on CI's software WebGL, too close to 4 to hold.
  test.setTimeout(360_000);
  // Every room shown, recorded in the page as it changes: the lesson's cutscene passes through
  // the dream without waiting for the test.
  await page.addInitScript(() => {
    const scenes: string[] = [];
    (window as unknown as { scenes: string[] }).scenes = scenes;
    new MutationObserver(() => {
      const scene = document.getElementById('game')?.getAttribute('data-scene');
      if (scene && scenes[scenes.length - 1] !== scene) scenes.push(scene);
    }).observe(document, { subtree: true, attributes: true, attributeFilter: ['data-scene'] });
  });
  // On the High Street with the cheese from the pub's pantry: the Song Master lets in only a
  // cheese delivery.
  await seedSave(page, {
    room: content.highStreet,
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: content.act1Added,
    stats: STATS,
    flags: { 'crows-marked': true, 'crows-explained': true },
    inventory: { items: ['broken-guitar', 'map', 'cheese'], pickedUp: ['map', 'cheese'] },
    visited: ['coach-station', 'opening', 'high-street'],
  });
  await continueGame(page);
  // His door is locked until he invites the cat up.
  await clickHotspot(page, content.flatDoor);
  await expect(game(page)).toHaveAttribute('data-say', content.flatDoorLocked);
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet);
  // The flyer is in the music shop, by the counter.
  await clickHotspot(page, content.musicShop);
  await expect(game(page)).toHaveAttribute('data-scene', content.musicShopRoom);
  await clickHotspot(page, content.lessonFlyer);
  await expect(inventoryItem(page, content.lessonFlyer)).toBeAttached();
  await clickHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet);
  await clickHotspot(page, content.intercom);
  await expect(game(page)).toHaveAttribute('data-say', /cheese delivery/i);
  await clickHotspot(page, content.flatDoor);
  await expect(game(page)).toHaveAttribute('data-scene', 'flat');
  // The lesson is a cutscene that plays on walking in, and goes on in the dream, where the Song
  // Master sings his song; back in the flat he gives the cat a copy and sees him out.
  await skipLines(page);
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet, { timeout: 30_000 });
  expect(await page.evaluate(() => (window as unknown as { scenes: string[] }).scenes)).toEqual(
    expect.arrayContaining(['flat', 'dream']),
  );
  await expect(inventoryItem(page, content.masterSong)).toBeAttached();

  await travel(page, content.places.pub, content.opening);
  await enterPub(page);
  await useItemOn(page, content.masterSong, content.secondCrow);
  // Edgar Allan Caw's one condition is met: his goal is reached, folding it away.
  await expectReached(page, 'convince-edgar');
});

test('Someone who lives here', async ({ page }) => {
  // Requirement: Act 1: the first show. Asked to play, the third crow says he won't vouch for a
  // tourist, which adds his condition (dialogue spec, "Objectives and triggers"); shown the
  // Mayor's approval once the cat has a job and a room in town, he vouches for him.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows', 'get-approval', 'do-chores', 'hired', 'get-job', 'get-address'],
    addedGoals: content.act1Added,
    stats: STATS,
    flags: { 'mayor-lead': true, 'crows-explained': true, 'room-rented': true, 'job-offered': true, 'milk-served': true },
    inventory: { items: ['guitar', 'mayors-approval', 'gutter-lane-key'], pickedUp: [] },
  });
  await continueGame(page);
  await stubDialogue(page, (body) => {
    if (body.reply !== null) {
      return {
        line: "I don't vouch for tourists. Prove you live here.",
        options: [{ text: 'Okay.' }],
        ended: false,
        fired: 'asked-for-proof',
      };
    }
    return { line: 'Tourists. Everywhere.', options: [{ text: 'Can I play?' }], ended: false };
  });
  await talkTo(page, content.thirdCrow);
  await expect(conversation(page)).toContainText('Tourists. Everywhere.', { timeout: 15_000 });
  // He asks for his condition only once the cat asks to play.
  await expect(goal(page, goalNamed('lives-here'))).toHaveCount(0);
  await conversation(page).getByRole('textbox').fill('Can I play on your stage?');
  await conversation(page).getByRole('textbox').press('Enter');
  await expect(conversation(page)).toContainText('Prove you live here.');
  await expect(goal(page, goalNamed('lives-here'))).not.toBeChecked();
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(goal(page, content.livesHereGoal)).not.toBeChecked();
  await useItemOn(page, content.mayorsApproval, content.thirdCrow);
  await expectReached(page, 'convince-russell');
  await expect(game(page)).toHaveAttribute('data-say', /vouch(es)? for you/i);
});

test('Reaching the last act', async ({ page }) => {
  // Requirement: Acts. Playing the prime slot once his name is cleared ends Act 3, and Act 4, the
  // encore, starts; which of its endings follows is chosen from the player's decisions and stats.
  test.slow();
  await seedSave(page, {
    room: 'holding-pen',
    act: '3',
    goals: [
      'find-out',
      'clear-name',
      'meet-detectives',
      'leave-home',
      'meet-at-station',
      'find-suspect',
      'find-motive',
      'question-band',
      'talk-case',
      'get-pass',
      'go-to-show',
      'rescue-song-master',
    ],
    addedGoals: ['find-out', 'clear-name', 'play-prime-slot'],
    stats: STATS,
    // Act 1's first show long over: the dog's song in the Holding Pen doesn't play again.
    flags: { 'ending-looks': true, 'dog-sang-first': true, 'crows-agreed': true, 'first-show-played': true },
    inventory: { items: ['guitar'], pickedUp: [] },
  });
  await continueGame(page);
  await clickHotspot(page, 'Stage');
  // The cat walks up to the stage, and then sings his song.
  await expect(game(page)).toHaveAttribute('data-cue', 'on', { timeout: 20_000 });
  await skipLines(page);
  await expect(game(page)).toHaveAttribute('data-act', '4', { timeout: 30_000 });
});

test('A goal tree that grows', async ({ page }) => {
  test.slow(); // each look's line is skipped before the next click
  // Requirement: The goals panel. Hidden goals show only once added, as an indented tree under
  // their parent; reaching a parent's last child reaches the parent, which folds into one ticked
  // line, and the chain is announced once, by its highest goal.
  const bundle = lighthouse(
    (json) => {
      json['content/acts.json'].acts[0].goals.push({
        id: 'keeper',
        name: 'Help the keeper',
        hidden: true,
        goals: [
          { id: 'oil', name: 'Fetch oil', hidden: true },
          { id: 'wick', name: 'Trim the wick', hidden: true },
          { id: 'match', name: 'Find a match', hidden: true },
        ],
      });
      json['content/rooms/jetty.json'].hotspots[0].interactions = [
        {
          verb: 'look',
          when: [{ not: { shown: 'oil' } }],
          effects: [{ say: 'The keeper left a list.' }, { addGoal: 'oil' }, { addGoal: 'wick' }, { addGoal: 'match' }],
        },
        ...['oil', 'wick', 'match'].map((id) => ({
          verb: 'look',
          when: [{ not: { goal: id } }],
          effects: [{ say: `Done: ${id}.` }, { reachGoal: id }],
        })),
      ];
    },
    {},
    '1.3',
  );
  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  const goals = page.getByRole('list', { name: 'Goals' });
  const news = page.getByRole('status');
  await expect(goals.getByRole('checkbox')).toHaveCount(1);
  await expect(goals).not.toContainText(/keeper|oil|wick|match/i);

  await clickHotspot(page, /tide table/i);
  const keeper = goals.getByRole('listitem').filter({ has: page.getByRole('checkbox', { name: 'Help the keeper' }) });
  await expect(keeper.getByRole('list').getByRole('checkbox')).toHaveCount(3);
  await expect(news).toContainText('New objective: Fetch oil');
  // Open from its header, with the pointer on it, so it stays open to be measured.
  const header = page.getByRole('button', { name: /^Goals/ });
  if ((await header.getAttribute('aria-expanded')) === 'true') await header.click();
  await header.click();
  const indent = async (name: string) => (await goal(page, name).boundingBox())?.x ?? 0;
  expect(await indent('Fetch oil')).toBeGreaterThan(await indent('Help the keeper'));
  expect(await indent('Help the keeper')).toBe(await indent('Light the lamp'));

  for (const id of ['oil', 'wick']) {
    await clickHotspot(page, /tide table/i);
    await expectReached(page, id);
  }
  await expect(goal(page, 'Help the keeper')).not.toBeChecked();
  await clickHotspot(page, /tide table/i);
  await expectReached(page, 'keeper');
  // Reached, it folds its children away, then fades from the panel.
  await expect(keeper.getByRole('list')).toHaveCount(0);
  await expect(goal(page, 'Help the keeper')).toHaveCount(0);
  await expect(news.getByText('Objective complete: Help the keeper')).toHaveCount(1);
  await expect(news.getByText('Objective complete: Find a match')).toHaveCount(0);
});

test('Folding the goals panel', async ({ page }) => {
  // Requirements: Folding the goals panel, Goals seen while folded. With a mouse it starts open; its header folds it to the
  // goal to work on and how many are left, and the choice is kept. Folded, a goal reached opens
  // it for a moment, ticked, then it folds again.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    stats: content.newStats,
    inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
  });
  await continueGame(page);
  const header = page.getByRole('button', { name: /^Goals/ });
  const list = page.getByRole('list', { name: 'Goals' });
  await expect(header).toHaveAttribute('aria-expanded', 'true');
  await expect(list).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('goals-open.png') });
  await header.click();
  await expect(header).toHaveAttribute('aria-expanded', 'false');
  await expect(list).toBeHidden();
  await expect(header).toHaveAccessibleName(/^Goals, \d+ to go: \S/);
  await page.screenshot({ path: test.info().outputPath('goals-folded.png') });

  await page.reload();
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(header).toHaveAttribute('aria-expanded', 'false');

  await useItemOn(page, content.guitar, content.sherylCaw);
  await expect(goal(page, goalNamed('working-guitar'))).toBeChecked({ timeout: 15_000 });
  await expect(header).toHaveAttribute('aria-expanded', 'true');
  await page.screenshot({ path: test.info().outputPath('goals-peek.png') });
  await expect(header).toHaveAttribute('aria-expanded', 'false', { timeout: 10_000 });
  await expect(list).toBeHidden();
});

test('The goals panel folds by itself', async ({ page }) => {
  // Requirement: The goals panel folds by itself. Left open, with the pointer off it, it folds to
  // its header after about 8 seconds; with the pointer on it, it stays open.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    stats: content.newStats,
    inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
  });
  await continueGame(page);
  const header = page.getByRole('button', { name: /^Goals/ });
  if ((await header.getAttribute('aria-expanded')) !== 'true') await header.click();
  await expect(header).toHaveAttribute('aria-expanded', 'true');
  await header.hover();
  await page.waitForTimeout(10_000);
  await expect(header).toHaveAttribute('aria-expanded', 'true');
  await page.mouse.move(640, 600);
  await expect(header).toHaveAttribute('aria-expanded', 'false', { timeout: 12_000 });
});

test('What a goal is about', async ({ page }) => {
  // Requirement: What a goal is about. Pointing at a goal shows its description under it; a click
  // keeps it open.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl'],
    stats: content.newStats,
    inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
  });
  await continueGame(page);
  // Opened by the player from its header: open by itself, its goals let clicks through to the scene.
  const header = page.getByRole('button', { name: /^Goals/ });
  if ((await header.getAttribute('aria-expanded')) === 'true') await header.click();
  await header.click();
  const name = page.locator('.goals-described .goals-name').first();
  await expect(name).toBeVisible();
  const about = page.locator(`#${await name.getAttribute('aria-describedby')}`);
  await expect(about).toBeHidden();
  await name.hover();
  await expect(about).toBeVisible();
  await expect(about).not.toBeEmpty();
  await page.screenshot({ path: test.info().outputPath('goal-about.png') });
  await name.click();
  await page.mouse.move(640, 600);
  await expect(about).toBeVisible();
});

test('Thinking of what to do next', async ({ page }) => {
  // Requirement: Thinking of what to do next. Left doing nothing for about 45 seconds, the cat
  // thinks of the goal the folded header shows, over his head.
  test.setTimeout(120_000);
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    stats: content.newStats,
    inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
  });
  await continueGame(page);
  const header = page.getByRole('button', { name: /^Goals/ });
  const now = ((await header.getAttribute('aria-label')) ?? '').replace(/^Goals, \d+ to go: /, '');
  expect(now).not.toBe('');
  const thought = page.locator('.speech.speech-thought');
  await expect(thought).toBeVisible({ timeout: 70_000 });
  await expect(thought).toContainText(now.slice(1));
  await page.screenshot({ path: test.info().outputPath('thinking.png') });
});

test('Reading the charts', async ({ page }) => {
  // Requirement: Ranking boards. A hotspot SHALL be able to be a board of a ranking: looking at
  // it SHALL play its own look, then show the chart as things stand, the player's line marked.
  // While a chart is open the room SHALL take no other input.
  const charted = lighthouse((json) => {
    json['content/rankings.json'] = {
      rankings: [
        {
          id: 'charts',
          name: 'Island Charts',
          entries: [
            { id: 'gulls', name: 'The Gulls', score: [{ value: 90 }] },
            { id: 'me', name: 'Paws', player: true, score: [{ value: 40 }] },
            { id: 'foghorn', name: 'Foghorn', score: [{ value: 10 }] },
          ],
        },
      ],
    };
    json['content/rooms/jetty.json'].hotspots[0].board = 'charts';
  });
  await serveBundle(page, 'lighthouse', charted);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  await clickHotspot(page, /tide table/i);
  const chart = page.getByRole('dialog', { name: 'Island Charts' });
  await expect(chart).toBeVisible();
  await expect(chart.getByRole('listitem')).toHaveText(['1The Gulls', '2Paws', '3Foghorn']);
  await expect(chart.locator('[aria-current]')).toHaveText('2Paws');
  await page.screenshot({ path: test.info().outputPath('chart.png') });
  await page.keyboard.press('Escape');
  await expect(chart).toBeHidden();
});
