import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import { fixtures, glb, scene } from '../fixtures/models/glb';
import {
  ARRIVAL,
  ARRIVAL_ANSWER,
  asRoomWrites,
  ARRIVAL_END,
  arrive,
  type Bundle,
  bundleProblem,
  bundleUrl,
  clickHotspot,
  clickItem,
  clickScene,
  content,
  enterPub,
  game,
  having,
  hotspot,
  hotspotIn,
  hotspotNamed,
  lookFor,
  lookToward,
  talkTo,
  inventoryItem,
  itemIn,
  itemNamed,
  lighthouse,
  lineAt,
  linesOf,
  manifest,
  openingSceneModel,
  playerPosition,
  pointAtHotspot,
  roomData,
  roomHint,
  scenePixel,
  scenePoint,
  seedSave,
  skipLines,
  continueGame,
  draftUrl,
  serveBundle,
  startOutsidePub,
  stubDialogue,
  SUPPORTED_SCHEMA,
  toHighStreet,
  useItemOn,
  travel,
  tuneStoryBundle,
  mirrored,
  sceneNodePoint,
} from './play';

/** Moves the mouse over the room at scene pixels, whatever size the canvas is drawn at. */
async function pointAt(page: Page, at: { x: number; y: number }): Promise<void> {
  const box = await page.locator('#game canvas').boundingBox();
  if (!box) throw new Error('no game canvas');
  const scale = box.width / 1280;
  await page.mouse.move(box.x + at.x * scale, box.y + at.y * scale);
}

// Acceptance tests for openspec/specs/scenes/spec.md.

test.use({ actionTimeout: 5_000 });

test('Opening scene', async ({ page }) => {
  // Requirement: Rooms. A new game plays the Arrival in the coach station: a coach comes and
  // goes, the cat introduces himself to the beetroot cop, whose chat then opens, and the player
  // has control there.
  test.slow();
  await page.goto('/');
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  await expect(hotspot(page, content.coach)).toBeAttached();
  await expect(hotspot(page, content.coach)).toHaveCount(0, { timeout: 10_000 });
  for (const line of ARRIVAL) {
    await expect(game(page)).toHaveAttribute('data-say', line, { timeout: 20_000 });
  }
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  await expect(hotspot(page, content.cop)).toBeAttached();
});

test('Clicking during the Arrival', async ({ page }) => {
  // Requirement: Rooms. The player has control once the Arrival ends: a click while its lines
  // are said walks nowhere and hushes none of them, nor the cop's answer as his chat opens.
  test.slow();
  // Every line said, recorded in the page as it changes: polling could miss a short one. The
  // click is sent from the page as the first line shows: one sent from the test can land after a
  // short line, and with it the Arrival, has ended on a loaded CI runner.
  await page.addInitScript((at) => {
    const said: string[] = [];
    (window as unknown as { said: string[] }).said = said;
    new MutationObserver(() => {
      const line = document.getElementById('game')?.getAttribute('data-say');
      if (!line || said[said.length - 1] === line) return;
      said.push(line);
      if (said.length > 1) return;
      const canvas = document.querySelector<HTMLCanvasElement>('#game canvas')!;
      const box = canvas.getBoundingClientRect();
      const scale = box.width / 1280;
      canvas.dispatchEvent(
        new PointerEvent('pointerdown', { bubbles: true, clientX: box.left + at.x * scale, clientY: box.top + at.y * scale }),
      );
    }).observe(document, { subtree: true, attributes: true, attributeFilter: ['data-say'] });
  }, content.pavement);
  await page.goto('/');
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-say', ARRIVAL[0]!, { timeout: 20_000 });
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 40_000 });
  expect(await page.evaluate(() => (window as unknown as { said: string[] }).said)).toEqual([...ARRIVAL, ARRIVAL_ANSWER]);
  // The Arrival's own moves leave the player by the cop regardless of the click; the click walks nowhere extra.
  expect(await playerPosition(page)).toEqual(ARRIVAL_END);
});

test('Skipping a cutscene', async ({ page }) => {
  // Requirement: Skipping a cutscene. While the Arrival plays, Skip is up; a press of it ends the
  // Arrival at once, the player where its moves leave him, with control back.
  await page.goto('/');
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-say', ARRIVAL[0]!, { timeout: 20_000 });
  const skip = page.getByRole('button', { name: 'Skip the cutscene' });
  await expect(skip).toBeVisible();
  await page.screenshot({ path: '/tmp/punland-skip.png' });
  await skip.click();
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 2_000 });
  await expect(skip).toBeHidden();
  expect(await playerPosition(page)).toEqual(ARRIVAL_END);
});

test('Skipping a walk in a cutscene', async ({ page }) => {
  // Requirement: Skipping a line. "." also cuts short a cutscene's walk: the Arrival's walks and
  // pauses go by at once, a press each, far quicker than they play.
  await page.goto('/');
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-say', ARRIVAL[0]!, { timeout: 20_000 });
  for (let i = 0; i < 60 && (await game(page).getAttribute('data-cue')) === 'on'; i++) {
    await page.keyboard.press('.');
    await page.waitForTimeout(50);
  }
  await expect(game(page)).toHaveAttribute('data-cue', 'off');
  expect(await playerPosition(page)).toEqual(ARRIVAL_END);
});

test('The coach station', async ({ page }) => {
  // Requirement: The coach station. Its hint, and the cop, the map stand, the departures board
  // and the way out.
  await arrive(page);
  await expect(page.getByText(roomHint('coach-station'))).toBeVisible();
  for (const name of [content.cop, content.mapStand, content.departures, content.wayOut]) {
    await expect(hotspot(page, name)).toBeAttached();
  }
});

test('Picking up a map', async ({ page }) => {
  // Requirement: The coach station. The map stand gives a free map, and then has only a line.
  await arrive(page);
  await clickHotspot(page, content.mapStand);
  await expect(game(page)).toHaveAttribute('data-say', linesOf(hotspotIn('coach-station', 'map-stand'))[0]!);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  await clickHotspot(page, content.mapStand);
  await expect(game(page)).toHaveAttribute('data-say', linesOf(hotspotIn('coach-station', 'map-stand-taken'))[0]!);
  await expect(inventoryItem(page, content.mapItem)).toHaveCount(1);
});

test('Looking at the departures board', async ({ page }) => {
  // Requirement: The coach station. The departures board has the coach home.
  await arrive(page);
  await clickHotspot(page, content.departures);
  await expect(game(page)).toHaveAttribute('data-say', linesOf(hotspotIn('coach-station', 'board'))[0]!);
});

test('The way out', async ({ page }) => {
  test.slow(); // the cop's lines first, then the map there and back
  // Requirement: The coach station. The way out opens the map, and the map goes to outside The
  // Three Crows, with no cop, no signposts and no exits but the pub's door; the way back to the
  // coach station is the map too.
  await startOutsidePub(page);
  await expect(page.getByText(roomHint('opening'), { exact: true })).toBeVisible();
  await expect(hotspot(page, content.cop)).toHaveCount(0);
  await expect(hotspot(page, content.places.highStreet)).toHaveCount(0);
  await expect(hotspot(page, content.places.coachStation)).toHaveCount(0);
  await travel(page, content.places.coachStation, content.coachStation);
});

test('Not before the pub is marked', async ({ page }) => {
  // Requirement: The map. Until the cop has marked The Three Crows on it, the map stays shut.
  const unmarkedMapLine = linesOf(
    (itemIn('map').onUse as { when?: unknown[] }[]).find(
      (u) => JSON.stringify(u.when) === JSON.stringify([{ world: 'street' }, { not: { flag: 'crows-marked' } }]),
    ),
  )[0]!;
  const unmarkedRoadLine = linesOf(
    (hotspotIn('coach-station', 'road').interactions as { when?: unknown[] }[]).find(
      (i) => JSON.stringify(i.when) === JSON.stringify([{ not: { flag: 'crows-marked' } }]),
    ),
  )[0]!;
  await arrive(page);
  await clickHotspot(page, content.mapStand);
  // Used, it stays shut and the cat says why, as the way out does; nothing is left held.
  await clickItem(page, content.mapItem);
  await expect(game(page)).toHaveAttribute('data-say', unmarkedMapLine);
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  await expect(inventoryItem(page, content.mapItem)).toHaveAttribute('aria-pressed', 'false');
  await clickHotspot(page, content.wayOut);
  await expect(game(page)).toHaveAttribute('data-say', unmarkedRoadLine);
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
});

test('The map', async ({ page }) => {
  // Requirement: The map. Using the map shows the places the cat knows about; a marked place
  // goes there, and closing the map goes back where it was opened.
  test.slow();
  await arrive(page);
  await clickHotspot(page, content.mapStand);
  // The map handed to the cop: he marks The Three Crows on it.
  await useItemOn(page, content.mapItem, content.cop);
  await expect(game(page)).not.toHaveAttribute('data-say', '', { timeout: 10_000 });
  await clickHotspot(page, content.wayOut);
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
  await expect(hotspot(page, content.places.coachStation)).toBeAttached();
  await expect(hotspot(page, content.places.pub)).toBeAttached();
  await expect(hotspot(page, content.places.highStreet)).toHaveCount(0);
  await expect(hotspot(page, content.places.cityHall)).toHaveCount(0);
  // No sign to close it by: the Map button beside the bag, pressed again.
  await page.getByRole('button', { name: content.mapItem, exact: true }).click();
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);

  await clickHotspot(page, content.wayOut);
  await clickHotspot(page, content.places.pub);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
  // Outside the pub is on the High Street: now the map marks it.
  await clickItem(page, content.mapItem);
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
  await expect(hotspot(page, content.places.highStreet)).toBeAttached();
  await clickHotspot(page, content.places.coachStation);
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation, { timeout: 15_000 });
});

test('Clicking a place’s building', async ({ page }) => {
  // Requirement: The map. A marked place's building on the map goes there too, as its pin does;
  // the building of a place not marked yet is not drawn, and does nothing.
  await seedSave(page, {
    room: 'coach-station',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { arrived: true, 'crows-marked': true },
    inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
  });
  await continueGame(page);
  await clickItem(page, content.mapItem);
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
  await expect(hotspot(page, content.places.pub)).toBeAttached();
  const townHall = sceneNodePoint(content.map, 'hit_mayors-office');
  await pointAt(page, townHall);
  await expect(game(page)).not.toHaveAttribute('data-hover', content.places.cityHall);
  const pub = sceneNodePoint(content.map, 'hit_pub');
  await pointAt(page, pub);
  await expect(game(page)).toHaveAttribute('data-hover', content.places.pub);
  await clickScene(page, pub);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening, { timeout: 15_000 });
});

test('The Holding Pen from the street', async ({ page }) => {
  // Requirement: Exits. The steps down beside The Three Crows lead to The Holding Pen once all
  // three crows have agreed, and its stairs lead back up to them.
  const steps = hotspotNamed('opening', 'stairs');
  const blockedLine = linesOf(having(hotspotIn('opening', 'stairs').interactions, { shown: 'play-crows' }))[0]!;
  await seedSave(page, {
    room: content.opening,
    act: '1',
    goals: [],
    // Sent to the crows for a slot: before that the door only says acts and staff.
    addedGoals: ['become-star', 'go-crows', 'play-crows'],
    stats: content.newStats,
    flags: { arrived: true, 'crows-marked': true },
    inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
  });
  await continueGame(page);
  await clickHotspot(page, steps);
  await expect(game(page)).toHaveAttribute('data-say', blockedLine, { timeout: 15_000 });
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);

  await seedSave(page, {
    room: content.opening,
    act: '2',
    goals: [],
    stats: content.newStats,
    flags: { arrived: true, 'crows-marked': true, 'crows-agreed': true, 'dog-sang-first': true, 'first-show-played': true },
    inventory: { items: ['guitar', 'map'], pickedUp: ['map'] },
  });
  await continueGame(page);
  await clickHotspot(page, steps);
  await expect(game(page)).toHaveAttribute('data-scene', 'holding-pen', { timeout: 15_000 });
  await clickHotspot(page, hotspotNamed('holding-pen', 'stairs'));
  await expect(game(page)).toHaveAttribute('data-scene', content.opening, { timeout: 15_000 });
});

test('The crowd watches the stage', async ({ page }) => {
  // Requirement: Characters face a point. Which way a character faces has no public mirror on
  // #game: the turn itself is checked in tests/unit/facing3d.test.ts. Here the Holding Pen, its
  // crowd placed with `faces`, is drawn with every one of them there to deal with.
  await seedSave(page, {
    room: 'holding-pen',
    act: '2',
    goals: [],
    stats: content.newStats,
    flags: { arrived: true, 'crows-marked': true, 'crows-agreed': true, 'dog-sang-first': true, 'first-show-played': true },
    inventory: { items: ['guitar', 'map'], pickedUp: ['map'] },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'holding-pen', { timeout: 15_000 });
  for (const name of [content.sherylCaw, content.bartender]) await expect(hotspot(page, name)).toBeAttached();
});

test('The rival plays his song on stage', async ({ page }) => {
  // Requirement: Gestures and performances (#498). The Holding Pen's cutscene has the rival
  // `perform: strum` through his song: the #game mirror shows him strumming as drawn (data-clips)
  // and the notes rising from him (data-notes), and he stops once the crowd calls for an encore.
  await seedSave(page, {
    room: 'holding-pen',
    act: '1',
    // All three crows have agreed: the dog sings first as the cat comes down.
    goals: ['play-crows'],
    stats: content.newStats,
    flags: { arrived: true, 'crows-marked': true, 'crows-agreed': true },
    inventory: { items: ['guitar', 'map'], pickedUp: ['map'] },
  });
  const rivalShow = having(roomData('holding-pen').onStart, { goal: 'play-crows' }, { not: { flag: 'dog-sang-first' } });
  const rivalLine = lineAt(rivalShow, 3);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'holding-pen', { timeout: 15_000 });
  await expect(game(page)).toHaveAttribute('data-say', rivalLine, { timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-clips', /(^| )rival:[^ ]*strum/, { timeout: 15_000 });
  await expect(game(page)).toHaveAttribute('data-notes', 'on', { timeout: 15_000 });
  await expect(game(page)).not.toHaveAttribute('data-clips', /(^| )rival:[^ ]*strum/, { timeout: 60_000 });
});

test('The map marks City Hall once Bob Marrow has given the lead', async ({ page }) => {
  // Requirement: The map. City Hall is marked only once Bob Marrow has told the cat about its
  // busking permits; the Mayor's office is through its grand door.
  const flags = { arrived: true, 'crows-marked': true, 'mayor-lead': true };
  await seedSave(page, {
    room: 'coach-station',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags,
    inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
  });
  await continueGame(page);
  await clickItem(page, content.mapItem);
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
  await clickHotspot(page, content.places.cityHall);
  await expect(game(page)).toHaveAttribute('data-scene', 'city-hall');
  await clickHotspot(page, content.mayorsDoor);
  await expect(game(page)).toHaveAttribute('data-scene', 'mayors-office', { timeout: 15_000 });
});

test('Walking', async ({ page }) => {
  // Requirement: Click to walk. The player character walks to the point clicked on the floor.
  await arrive(page);
  await clickScene(page, content.pavement);
  // At a walking pace of 1.5 m/s (#492) the way there takes a few seconds, not one.
  await expect
    .poll(
      async () => {
        const at = await playerPosition(page);
        return at && Math.hypot(at.x - content.pavement.x, at.y - content.pavement.y);
      },
      { timeout: 15_000 },
    )
    .toBeLessThan(24);
});

test('Walking with the arrow keys', async ({ page }) => {
  // Requirement: Click to walk. The arrow keys walk the cat too, the way they point on screen,
  // while one is held, and he stops when it is let go.
  await arrive(page);
  const from = (await playerPosition(page))!;
  await page.keyboard.down('ArrowLeft');
  await expect.poll(async () => from.x - (await playerPosition(page))!.x, { timeout: 10_000 }).toBeGreaterThan(30);
  await page.keyboard.up('ArrowLeft');
  await expect(game(page)).toHaveAttribute('data-player-animation', 'idle', { timeout: 10_000 });
  const stopped = (await playerPosition(page))!;
  await page.waitForTimeout(500);
  expect(await playerPosition(page)).toEqual(stopped);
  await page.keyboard.down('ArrowUp');
  await expect.poll(async () => stopped.y - (await playerPosition(page))!.y, { timeout: 10_000 }).toBeGreaterThan(5);
  await page.keyboard.up('ArrowUp');
});

test('The player sits on the bench, and stands to walk off', async ({ page }) => {
  // Requirement: The player sits (#502). The coach station's bench is a seat: Sit on walks the
  // cat to it and sits him down (data-player-animation sit); a click on the floor stands him up
  // and walks him there.
  await arrive(page);
  // Snoop Hog sits in the middle of the bench: the cat points along it to a free end.
  const benchPattern = hotspotNamed('coach-station', 'bench');
  const bench = hotspot(page, benchPattern);
  await expect.poll(() => bench.boundingBox()).not.toBeNull();
  const box = (await bench.boundingBox())!;
  let spot: { x: number; y: number } | null = null;
  for (const fy of [0.6, 0.75, 0.45, 0.9]) {
    for (const fx of [0.08, 0.15, 0.25, 0.92, 0.85, 0.75]) {
      const at = { x: box.x + box.width * fx, y: box.y + box.height * fy };
      await page.mouse.move(at.x, at.y);
      if (benchPattern.test((await game(page).getAttribute('data-hover')) ?? '')) {
        spot = at;
        break;
      }
    }
    if (spot) break;
  }
  expect(spot, 'a free end of the bench to point at').not.toBeNull();
  await page.mouse.click(spot!.x, spot!.y);
  await expect(game(page)).toHaveAttribute('data-player-animation', 'sit', { timeout: 20_000 });
  const seated = await playerPosition(page);
  await clickScene(page, content.pavement);
  await expect(game(page)).not.toHaveAttribute('data-player-animation', 'sit', { timeout: 10_000 });
  await expect
    .poll(
      async () => {
        const at = await playerPosition(page);
        return at && seated && Math.hypot(at.x - seated.x, at.y - seated.y);
      },
      { timeout: 15_000 },
    )
    .toBeGreaterThan(24);
});

test('Doors open as the cat and the dog go through them', async ({ page }) => {
  // Requirement: Doors (#503). Going into the music shop, the High Street's shop door opens as the
  // cat goes through it, before the room changes (data-doors), and the shop's own as he comes in;
  // in the shop's cutscene the dog leaves through it (`exit`), and it opens again.
  test.setTimeout(120_000);
  await seedSave(page, {
    room: content.highStreet,
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { 'crows-marked': true },
    inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
    visited: ['coach-station', 'opening', 'high-street'],
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet);
  // What #game says as it changes: the room, the doors open and the line up, in turn.
  await page.evaluate(() => {
    const el = document.querySelector<HTMLElement>('#game')!;
    const log: string[] = [];
    (window as unknown as { doorLog: string[] }).doorLog = log;
    const note = () => log.push(`${el.dataset.scene}|${el.dataset.doors ?? ''}|${el.dataset.say ?? ''}`);
    new MutationObserver(note).observe(el, { attributes: true, attributeFilter: ['data-scene', 'data-doors', 'data-say'] });
  });
  await clickHotspot(page, content.musicShop);
  await expect(game(page)).toHaveAttribute('data-scene', 'music-shop', { timeout: 20_000 });
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 60_000 });
  const log = await page.evaluate(() => (window as unknown as { doorLog: string[] }).doorLog);
  const inShop = log.findIndex((entry) => entry.startsWith('music-shop|'));
  expect(log.slice(0, inShop).some((entry) => /^high-street\|shop\|/.test(entry))).toBe(true);
  const rivalExitLine = lineAt(roomData('music-shop').onStart[0], 3);
  const gig = log.findIndex((entry) => entry.endsWith(`|${rivalExitLine}`));
  expect(gig).toBeGreaterThan(inShop);
  expect(log.slice(inShop, gig).some((entry) => /^music-shop\|door\|/.test(entry))).toBe(true);
  expect(log.slice(gig).some((entry) => /^music-shop\|door\|/.test(entry))).toBe(true);
});

test('The cat reaches for the map on its stand at mid height', async ({ page }) => {
  // Requirement: Interactions fit what they reach (#500). The coach station's map is on a stand
  // about waist high: picking it up, the cat plays `reach_mid`, not a pickup from the floor.
  await arrive(page);
  await clickHotspot(page, content.mapStand);
  await expect(game(page)).toHaveAttribute('data-player-animation', 'reach_mid', { timeout: 20_000 });
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
});

test('Walking at a ground pace', async ({ page }) => {
  // Requirement: Click to walk. In a room in metres the player walks at a real ground pace (1.5 m/s,
  // #492), and the walk clip steps at that pace (data-player-stride), so the feet don't slide.
  await arrive(page);
  const from = await game(page).getAttribute('data-player');
  // Across and into the depth of the room, where a pace on screen was several times too fast on the floor.
  const [x] = from!.split(',').map(Number);
  // Readings each frame from when the walk starts until it ends, by the page's own clock: the pace
  // from the first to the last.
  const walking = page.evaluate(
    () =>
      new Promise<{ mps: number; stride: number; ms: number }>((resolve) => {
        const game = document.querySelector<HTMLElement>('#game')!;
        const read = () => (game.dataset.player ?? '').split(',').map(Number) as [number, number];
        const samples: { t: number; at: [number, number]; stride: number }[] = [];
        // Timed by the frames' own clock, which the game's walk is stepped by too.
        const frame = (t: number) => {
          if (game.dataset.playerAnimation === 'walk') {
            samples.push({ t, at: read(), stride: Number(game.dataset.playerStride) });
            if (samples.length < 600) return requestAnimationFrame(frame);
          } else if (samples.length === 0) {
            return requestAnimationFrame(frame);
          }
          // A long walk, so a frame either end is little of it (CI's software renderer draws slowly).
          const walking = samples;
          const first = walking[0]!;
          const last = walking.at(-1)!;
          const ms = last.t - first.t;
          const strides = walking.slice(Math.floor(walking.length / 3)).map((s) => s.stride).sort((a, b) => a - b);
          resolve({
            mps: Math.hypot(last.at[0] - first.at[0], last.at[1] - first.at[1]) / (ms / 1000),
            stride: strides[Math.floor(strides.length / 2)] ?? 0,
            ms,
          });
        };
        requestAnimationFrame(frame);
      }),
  );
  await clickScene(page, scenePoint(content.coachStation, { x: x! + 4, z: -2.2 }));
  const walked = await walking;
  expect(from).not.toBeNull();
  expect(walked.ms, 'walked a while').toBeGreaterThan(1500);
  // The pace in metres a second (frames on a software renderer come unevenly, so roughly).
  expect(walked.mps).toBeGreaterThan(1.1);
  expect(walked.mps).toBeLessThan(2.1);
  expect(walked.stride).toBeGreaterThan(1.0);
  expect(walked.stride).toBeLessThan(2.0);
});

test('Turning round', async ({ page }) => {
  // Requirement: Turning. Walking back the way he came, the player turns on the spot over a few
  // frames (about a third of a second for half a turn, #493), never in one, then walks.
  await arrive(page);
  const [x] = (await game(page).getAttribute('data-player'))!.split(',').map(Number);
  await clickScene(page, scenePoint(content.coachStation, { x: x!, z: -2 }));
  await expect
    .poll(async () => Number((await game(page).getAttribute('data-player'))!.split(',')[1]), { timeout: 15_000 })
    .toBeLessThan(-1.5);
  await expect(game(page)).toHaveAttribute('data-player-animation', 'idle', { timeout: 15_000 });
  // Facing into the room, away from the camera; now back towards it, read each frame.
  const turning = page.evaluate(
    () =>
      new Promise<{ ms: number; fastest: number; steps: number }>((resolve) => {
        const game = document.querySelector<HTMLElement>('#game')!;
        const yaw = () => Number(game.dataset.playerYaw);
        const start = yaw();
        let last = { t: 0, yaw: start };
        let began = 0;
        let fastest = 0;
        let steps = 0;
        const frame = (t: number) => {
          const now = yaw();
          const turned = Math.abs(((now - last.yaw + 540) % 360) - 180);
          if (turned > 0) {
            if (!began) began = last.t || t;
            else fastest = Math.max(fastest, turned / ((t - last.t) / 1000));
            steps++;
          }
          last = { t, yaw: now };
          // Turned to the camera (0°), give or take.
          if (Math.abs(now) <= 5 && began) return resolve({ ms: t - began, fastest, steps });
          if (t - (began || t) > 3000) return resolve({ ms: Infinity, fastest, steps });
          requestAnimationFrame(frame);
        };
        requestAnimationFrame((t) => {
          last = { t, yaw: start };
          requestAnimationFrame(frame);
        });
      }),
  );
  await clickScene(page, scenePoint(content.coachStation, { x: x!, z: -0.3 }));
  const turn = await turning;
  expect(turn.steps, 'turned over several frames').toBeGreaterThan(1);
  expect(turn.ms).toBeGreaterThanOrEqual(250);
  expect(turn.ms).toBeLessThan(1500);
  // At most about 9 radians (516°) a second, however long the frames are.
  expect(turn.fastest).toBeLessThan(600);
});

test('Hovering a hotspot', async ({ page }) => {
  // Requirement: Hotspots. Hotspots show their name on hover.
  test.slow(); // the walk up to the pub, as the other tests that start outside it
  await startOutsidePub(page);
  await pointAtHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-hover', content.pubDoor);
});

test('Clicking a hotspot', async ({ page }) => {
  // Requirement: Hotspots. Clicking one walks the character to it and its action happens.
  await arrive(page);
  const start = await playerPosition(page);
  await clickHotspot(page, content.board);
  await expect(game(page)).toHaveAttribute('data-say', /\S/);
  expect(await playerPosition(page)).not.toEqual(start);
});

test('Entering the pub', async ({ page }) => {
  test.slow(); // the walk up the road takes the cop's lines first
  // Requirement: Exits. Clicking the pub door in the opening scene enters the pub interior.
  await startOutsidePub(page);
  await enterPub(page);
  // Within 2 scene px: a room in metres (#233) puts it where its converted point is drawn.
  await expect.poll(async () => distance(await playerPosition(page), content.pubEntrance)).toBeLessThanOrEqual(2);
  // The three crows bar the door back out until each has been talked to.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { 'talked-sheryl-caw': true, 'talked-second-crow': true, 'talked-third-crow': true },
  });
  await continueGame(page);
  await clickHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
  // Within 2 scene px: a room in metres (#233) puts it where its converted point is drawn.
  await expect.poll(async () => distance(await playerPosition(page), content.outsidePub)).toBeLessThanOrEqual(2);
});

test('The High Street, by the map', async ({ page }) => {
  test.slow(); // the walk up the road takes the cop's lines first, as in Entering the pub
  // Requirement: The map is the way to navigate. The map goes to the High Street, with the music
  // shop and the Song Master's intercom, no signposts, and the flyer on the Co-op's noticeboard;
  // back to the pub by the map too.
  await startOutsidePub(page);
  await toHighStreet(page);
  for (const name of [content.musicShop, content.intercom]) {
    await expect(hotspot(page, name)).toBeAttached();
  }
  for (const name of [content.places.pub, content.places.cityHall]) {
    await expect(hotspot(page, name)).toHaveCount(0);
  }
  await expect(hotspot(page, content.lessonFlyer)).toHaveCount(0);
  await lookToward(page, content.coOp, 'right');
  await talkTo(page, content.coOp);
  await expect(game(page)).toHaveAttribute('data-scene', content.coOpRoom, { timeout: 20_000 });
  // The noticeboard is past the left of the Co-op's first view.
  await lookToward(page, content.lessonFlyer, 'left');
  await expect(hotspot(page, content.lessonFlyer)).toBeVisible();
  await travel(page, content.places.pub, content.opening);
});

test('Looking at the Wall of Fame', async ({ page }) => {
  test.slow(); // the walk up the road takes the cop's lines first
  // Requirement: The Three Crows. The pub's Wall of Fame has its visual-pun photos, bands of
  // animals and vegetables, shown up close one by one (Requirement: Pictures).
  await startOutsidePub(page);
  await enterPub(page);
  // The crows are spread along the pub, one at each end, so each is looked for.
  for (const name of [content.sherylCaw, content.secondCrow, content.thirdCrow]) {
    await lookFor(page, name);
    await expect(hotspot(page, name)).toBeVisible();
  }
  // A pub floor, tables and couches: no stage (the first show is downstairs).
  await expect(hotspot(page, hotspotNamed('holding-pen', 'stage'))).toHaveCount(0);
  await clickHotspot(page, content.wallOfFame);
  for (const photo of linesOf(hotspotIn('pub', 'fame'))) {
    // A line stays up longer the longer it is (speechMs: 60 ms a character, the first photo's
    // 7.5 s), with a pause before the next: time enough for the longest and its pause.
    await expect(game(page)).toHaveAttribute('data-say', photo, { timeout: 20_000 });
    await expect(game(page)).toHaveAttribute('data-picture', /^pictures\/pub\/fame-/);
  }
  await expect(game(page)).toHaveAttribute('data-picture', '', { timeout: 15_000 });
});

test('Swapping art (scene model)', async ({ page }) => {
  // Requirement: Placeholder art. Replacing a room's scene model needs no change to game logic.
  test.slow(); // the walk up the road takes the cop's lines first, then the pub door
  await page.route(`**${openingSceneModel}`, (route) =>
    route.fulfill({ status: 200, contentType: 'model/gltf-binary', body: Buffer.from(fixtures.magentaScene()) }),
  );
  await startOutsidePub(page);
  // The toon ramp gives the backdrop two tones and the grain overlay sits above the canvas, so
  // the pixel is strongly magenta rather than exactly #FF00FF.
  await expect
    .poll(async () => {
      const [r = 0, g = 255, b = 0] = await scenePixel(page, { x: 40, y: 300 });
      return r > 150 && b > 150 && g < 80;
    })
    .toBe(true);
  await pointAtHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-hover', content.pubDoor);
  await clickHotspot(page, content.pubDoor);
  // The swapped scene has no floor of its own to walk: the walk to the door takes a while.
  await expect(game(page)).toHaveAttribute('data-scene', content.pubInterior, { timeout: 30_000 });
});

type Json = Record<string, any>;

/**
 * Where the Coach Stop's coach stops, where its cop walks to, and where the coach drives off to,
 * in scene pixels; the room writes them as the coach station does (`asRoomWrites`, #233).
 */
const STOP = { x: 300, y: 541 };
const COP_TO = { x: 700, y: 560 };
const GONE = { x: 1900, y: 541 };
/** Far enough off-screen that the coach is out of sight for a few seconds as it drives in. */
const COMING = { x: -2000, y: 541 };
const written = (pixel: { x: number; y: number }) => asRoomWrites('coach-station', pixel);

/** Scene px between a position (if there is one) and a point. */
const distance = (at: { x: number; y: number } | null, to: { x: number; y: number }) =>
  at ? Math.hypot(at.x - to.x, at.y - to.y) : Infinity;

/**
 * A fixture game, the Coach Stop, laid out on the coach station's scene model with its coach and
 * cop (Tune Story's own content stays as it is: its cutscenes come from Annie). A new game's
 * cutscene drives the coach in from off-screen to its stop, the cop says a line, the coach drives
 * out past the frame's other edge, and the cop walks over and says another. `edit` changes its
 * files before the manifest lists them.
 */
function coachStop(edit?: (json: Json) => void): Bundle {
  const station = tuneStoryBundle().json['content/rooms/coach-station.json'] as Json;
  const coach = station.hotspots.find((spot: Json) => spot.id === 'coach');
  const cop = station.hotspots.find((spot: Json) => spot.id === 'cop');
  const json: Json = {
    'content/worlds.json': { worlds: [{ id: 'town', name: 'Town', start: 'stop' }] },
    'content/items.json': { start: [], items: {} },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      // The room's own view while the cop speaks (no close-up, schema 1.75): the tests here watch
      // where the coach is drawn, and a close-up cuts the camera away at the cop's line.
      characters: [{ id: 'cop', name: 'Cop', model: 'character/cop', closeUp: false }],
    },
    'content/objects.json': { objects: [{ id: 'coach', name: 'Coach', model: 'object/coach' }] },
    'content/stats.json': { stats: [] },
    'content/acts.json': { acts: [{ id: 'one', name: 'Chapter One', goals: [{ id: 'arrive', name: 'Arrive' }] }] },
    'content/rooms/stop.json': {
      model: 'scene/stop',
      world: 'town',
      label: 'THE COACH STOP',
      place: { verb: 'At', name: 'the coach stop' },
      hint: 'Mind the coach.',
      start: station.start,
      walkable: station.walkable,
      hotspots: [
        { id: 'coach', name: 'Coach', verb: 'Look at', target: { entity: 'coach', at: written(STOP) }, walkTo: coach.walkTo, interactions: [] },
        // The cop as placed, without the Tune Story acts and items its presence names.
        { ...cop, name: 'Cop', presentWhen: undefined, interactions: [{ verb: 'talk', effects: [{ say: 'Move along.', by: 'cop' }] }] },
      ],
      onStart: [
        {
          when: [{ not: { flag: 'arrived' } }],
          effects: [
            { move: 'coach', from: written(COMING), to: written(STOP) },
            { say: 'All change!', by: 'cop' },
            { move: 'coach', to: written(GONE) },
            { move: 'cop', to: written(COP_TO) },
            { say: 'Welcome to town.', by: 'cop' },
            { set: 'arrived', to: true },
          ],
        },
      ],
    },
    'assets/models.json': {
      models: [
        { id: 'scene/stop', kind: 'scene', model3d: { file: 'models/scenes/stop.glb', placeholder: false } },
        {
          id: 'character/protagonist',
          kind: 'character',
          model3d: { file: 'models/characters/protagonist.glb', placeholder: false },
        },
        { id: 'character/cop', kind: 'character', model3d: { file: 'models/characters/cop.glb', placeholder: false } },
        { id: 'object/coach', kind: 'object', model3d: { file: 'models/objects/coach.glb', placeholder: false } },
      ],
    },
  };
  edit?.(json);
  const version = `${SUPPORTED_SCHEMA.major}.${SUPPORTED_SCHEMA.minor}`;
  return {
    manifest: manifest('coach-stop', 'The Coach Stop', version, 'town', json),
    json,
    models: {
      'models/scenes/stop.glb': 'models/scenes/coach-station.glb',
      'models/characters/protagonist.glb': 'models/characters/protagonist.glb',
      'models/characters/cop.glb': 'models/characters/cop.glb',
      'models/objects/coach.glb': 'models/objects/coach.glb',
    },
  };
}

/** The centre of a hotspot's button, in scene pixels: it lies over where the hotspot is drawn. */
async function drawnAt(page: Page, name: RegExp): Promise<{ x: number; y: number }> {
  const canvas = await page.locator('#game canvas').boundingBox();
  const box = await hotspot(page, name).boundingBox();
  if (!canvas || !box) throw new Error(`no hotspot ${name}`);
  const scale = canvas.width / 1280;
  return { x: (box.x + box.width / 2 - canvas.x) / scale, y: (box.y + box.height / 2 - canvas.y) / scale };
}

/**
 * Where a hotspot's button is, in scene pixels, once it holds still: the camera eases back from
 * the close-up of the last line after the cutscene ends, and a room's buttons are laid out a
 * moment after it shows, so a button read too soon is where the view was a frame or two ago.
 */
async function settledAt(page: Page, name: RegExp): Promise<{ x: number; y: number }> {
  let last = await drawnAt(page, name);
  await expect
    .poll(async () => {
      await page.waitForTimeout(250);
      const now = await drawnAt(page, name);
      const moved = Math.hypot(now.x - last.x, now.y - last.y);
      last = now;
      return moved;
    }, { timeout: 15_000, intervals: [0], message: `${name} holds still` })
    .toBeLessThan(1);
  return last;
}

/**
 * Where a hotspot's button is, in scene pixels, the moment `line` is said: the effects after a
 * line run at once, so a move after it is already under way by the time a test polls.
 */
async function drawnWhenSaid(page: Page, line: string, id: string): Promise<{ x: number; y: number }> {
  return page.evaluate(
    ([line, id]) =>
      new Promise<{ x: number; y: number }>((resolve) => {
        const game = document.querySelector<HTMLElement>('#game')!;
        new MutationObserver((_, observer) => {
          if (game.dataset.say !== line) return;
          observer.disconnect();
          const canvas = game.querySelector('canvas')!.getBoundingClientRect();
          const box = game.querySelector(`button[data-hotspot="${id}"]`)!.getBoundingClientRect();
          const scale = canvas.width / 1280;
          resolve({ x: (box.x + box.width / 2 - canvas.x) / scale, y: (box.y + box.height / 2 - canvas.y) / scale });
        }).observe(game, { attributeFilter: ['data-say'] });
      }),
    [line, id] as const,
  );
}

/**
 * Starts a new game of the Coach Stop, and waits for its cutscene to begin. The cutscene takes
 * about ten seconds: a test that calls this is `test.slow()`.
 */
async function coachStopGame(page: Page): Promise<void> {
  await serveBundle(page, 'coach-stop', coachStop());
  await page.goto(bundleUrl('coach-stop'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'stop');
  await expect(game(page)).toHaveAttribute('data-cue', 'on');
}

test('Driving in and out of the frame', async ({ page }) => {
  // Requirement: Moves. A `move` effect SHALL send a character or object that a hotspot of the
  // current room places to a scene point, first putting it at a `from` point when given; an
  // object glides, the effects after it run once it arrives, and its points MAY be off-screen.
  test.slow();
  await coachStopGame(page);
  const stopped = drawnWhenSaid(page, 'All change!', 'coach');
  await expect(hotspot(page, /^coach$/i)).toHaveCount(0);
  expect(Math.abs((await stopped).x - STOP.x)).toBeLessThan(200);
  await expect(hotspot(page, /^coach$/i)).toHaveCount(0, { timeout: 15_000 });
  await expect(game(page)).toHaveAttribute('data-moved', new RegExp(`coach:${mirrored(written(GONE))}`));
});

test('Walking, then speaking', async ({ page }) => {
  // Requirement: Moves. A character walks to where a `move` sends it, and the line after the
  // move is said once it gets there.
  test.slow();
  await coachStopGame(page);
  const start = await drawnAt(page, /^cop$/i);
  const there = await drawnWhenSaid(page, 'Welcome to town.', 'cop');
  expect(Math.abs(there.x - COP_TO.x)).toBeLessThan(Math.abs(start.x - COP_TO.x));
  expect(Math.abs(there.x - COP_TO.x)).toBeLessThan(100);
});

test('Where it was left', async ({ page }) => {
  // Requirement: Moves. Where a moved entity ends up SHALL be kept in the save.
  test.slow();
  await coachStopGame(page);
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 20_000 });
  const there = await settledAt(page, /^cop$/i);
  await page.goto(bundleUrl('coach-stop'));
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'stop');
  await expect(game(page)).toHaveAttribute('data-moved', `coach:${mirrored(written(GONE))} cop:${mirrored(written(COP_TO))}`);
  await expect(hotspot(page, /^cop$/i)).toBeAttached();
  const again = await settledAt(page, /^cop$/i);
  expect(Math.abs(again.x - there.x)).toBeLessThan(20);
  await expect(hotspot(page, /^coach$/i)).toHaveCount(0);
  await expect(game(page)).toHaveAttribute('data-say', '');
});

test('Moving what is not placed', async ({ page }) => {
  // Requirement: Moves. The player's points stay on the floor, and a move of anything else
  // than the player or a placed character or object is refused by the content check.
  const offFloor = coachStop((json) =>
    json['content/rooms/stop.json'].onStart[0].effects.push({ move: 'player', to: { x: 640, y: 100 } }),
  );
  await serveBundle(page, 'coach-stop', offFloor);
  await page.goto(bundleUrl('coach-stop'));
  await expect(bundleProblem(page)).toContainText('rooms/stop.json');
  await expect(bundleProblem(page)).toContainText('onStart[0].effects[6].to');
  await expect(page.getByRole('button', { name: 'New game', disabled: false })).toBeHidden();
});

test('Going into the kitchen', async ({ page }) => {
  test.slow(); // three walks across the kitchen, each to a line
  // Requirement: The kitchen. Through the swing door at the end of the bar, the kitchen: the
  // range, the sink and the dish rack to look at, and the door back out to the bar.
  // By the bar, the kitchen's swing door in view at the end of the 27 m pub.
  await seedSave(page, { room: 'pub', act: '1', goals: [], stats: content.newStats, flags: {}, at: { x: 2.5, z: -1.5 } });
  await continueGame(page);
  await clickHotspot(page, hotspotNamed('pub', 'kitchen'));
  // Along the 27 m pub to the swing door, through it as it opens (#503), then the fade.
  await expect(game(page)).toHaveAttribute('data-scene', 'kitchen', { timeout: 30_000 });
  const stoveLine = linesOf(having(hotspotIn('kitchen', 'stove').interactions, { not: { flag: 'chef-briefed' } }))[0]!;
  const sinkLine = linesOf(having(hotspotIn('kitchen', 'sink').interactions, { not: { has: 'dirty-plate' } })).at(-1)!;
  const rackLine = linesOf(
    (hotspotIn('kitchen', 'dish-rack').interactions as { verb: string; when?: unknown }[]).find((i) => i.verb === 'look' && !i.when),
  )[0]!;
  for (const [name, line] of [
    [hotspotNamed('kitchen', 'stove'), stoveLine],
    [hotspotNamed('kitchen', 'sink'), sinkLine], // the last line, once he has a dirty plate
    [hotspotNamed('kitchen', 'dish-rack'), rackLine],
  ] as const) {
    await clickHotspot(page, name);
    await expect(game(page)).toHaveAttribute('data-say', line, { timeout: 15_000 });
  }
  await clickHotspot(page, hotspotNamed('kitchen', 'door'));
  // Across the kitchen to its door at a walking pace of 1.5 m/s (#492), then the fade: several seconds.
  await expect(game(page)).toHaveAttribute('data-scene', 'pub', { timeout: 15_000 });
});

/** The Lighthouse with its keeper walking rounds of the jetty, from where he stands to its far left. */
const KEEPER_FAR = { x: -1.6, z: -1.3 };
function keeperOnRounds(): Bundle {
  return lighthouse((json) => {
    const keeper = json['content/rooms/jetty.json'].hotspots.find((h: { id: string }) => h.id === 'keeper');
    keeper.target.patrol = { path: [KEEPER_FAR], pauseMs: 2500 };
  });
}

/** Where the keeper's button is once the room is drawn and it is laid out over him. */
async function keeperDrawn(page: Page): Promise<{ x: number; y: number }> {
  await expect.poll(() => hotspot(page, /keeper/i).boundingBox(), { timeout: 20_000 }).not.toBeNull();
  return drawnAt(page, /keeper/i);
}

test('Walking the rounds', async ({ page }) => {
  // Requirement: Characters walk their rounds. A character whose placement has a patrol SHALL
  // walk from where it stands through each of its points and back, again and again, playing its
  // walk, and idle at each point.
  test.slow();
  await serveBundle(page, 'lighthouse', keeperOnRounds());
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  const start = await keeperDrawn(page);
  await expect.poll(async () => Math.abs(start.x - (await drawnAt(page, /keeper/i)).x), { timeout: 20_000 }).toBeGreaterThan(80);
});

test('Stopping to talk', async ({ page }) => {
  // Requirement: Characters walk their rounds. When the player points at or goes to a character
  // on its rounds, it SHALL stop where it is and turn to the player, the player walks up beside
  // it, and it stays while they talk; afterwards it walks on from there.
  test.slow();
  await serveBundle(page, 'lighthouse', keeperOnRounds());
  await stubDialogue(page, () => ({ line: 'Mind the tide.', options: [], ended: false }));
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  const start = await keeperDrawn(page);
  await expect.poll(async () => Math.abs(start.x - (await drawnAt(page, /keeper/i)).x), { timeout: 30_000 }).toBeGreaterThan(150);
  // Pointed at (again where he has got to, on a slow machine), he stops where he is, and stays
  // there for longer than his pause at a point would last.
  await expect
    .poll(async () => {
      await pointAtHotspot(page, /keeper/i);
      return game(page).getAttribute('data-hover');
    }, { timeout: 15_000 })
    .toBe('Keeper');
  const stopped = await drawnAt(page, /keeper/i);
  await page.waitForTimeout(6000);
  expect(Math.abs((await drawnAt(page, /keeper/i)).x - stopped.x)).toBeLessThan(4);
  await clickHotspot(page, /keeper/i);
  await expect(page.getByRole('dialog')).toBeVisible({ timeout: 15_000 });
  // The player came up beside him where he stopped (the jetty is the coach station's scene, its
  // points in metres), not to the hotspot's walk-to point.
  const player = await playerPosition(page);
  const drawn = scenePoint('coach-station', { x: player!.x, z: player!.y });
  expect(Math.abs(drawn.x - stopped.x)).toBeLessThan(200);
  await page.getByRole('dialog').getByRole('button', { name: 'Leave' }).click();
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-close-up', '');
  await page.mouse.move(5, 5);
  const after = await drawnAt(page, /keeper/i);
  await expect
    .poll(async () => Math.abs((await drawnAt(page, /keeper/i)).x - after.x), { timeout: 30_000 })
    .toBeGreaterThan(40);
});

/** The Lighthouse with its keeper coming and going from the jetty's far left; every roll of the dice `roll`. */
async function keeperVisiting(page: Page, visit: { stayMs: number; awayMs: number }, roll: number): Promise<void> {
  await page.addInitScript((r) => {
    Math.random = () => r;
  }, roll);
  await serveBundle(
    page,
    'lighthouse',
    lighthouse((json) => {
      const keeper = json['content/rooms/jetty.json'].hotspots.find((h: { id: string }) => h.id === 'keeper');
      keeper.target.visit = { from: KEEPER_FAR, ...visit };
    }),
  );
}

test('Coming in', async ({ page }) => {
  // Requirement: Townsfolk come and go. A character with a visit that is away as the room is
  // shown SHALL not be in the room, and once its time away is over it walks in and can be clicked.
  test.slow();
  // Rolled 0.95 of its round: away, for the last 3 s of its time away.
  await keeperVisiting(page, { stayMs: 57_000, awayMs: 3000 }, 0.95);
  await stubDialogue(page, () => ({ line: 'Mind the tide.', options: [], ended: false }));
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect(hotspot(page, /keeper/i)).toHaveCount(0);
  const came = await keeperDrawn(page);
  await expect.poll(async () => Math.abs(came.x - (await drawnAt(page, /keeper/i)).x), { timeout: 20_000 }).toBeGreaterThan(40);
  await clickHotspot(page, /keeper/i);
  await expect(page.getByRole('dialog')).toBeVisible({ timeout: 15_000 });
});

test('Going out', async ({ page }) => {
  // Requirement: Townsfolk come and go. Once a character with a visit has stayed its time, it
  // SHALL walk out to its visit's point and be gone from the room.
  test.slow();
  await keeperVisiting(page, { stayMs: 3000, awayMs: 600_000 }, 0);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await keeperDrawn(page);
  await expect(hotspot(page, /keeper/i)).toHaveCount(0, { timeout: 30_000 });
});

test('Not while talking', async ({ page }) => {
  // Requirement: Townsfolk stay for the player. A character with a visit SHALL never leave while the
  // player talks with it: it stays through the conversation, and leaves only after.
  test.slow();
  await keeperVisiting(page, { stayMs: 4000, awayMs: 600_000 }, 0);
  await stubDialogue(page, () => ({ line: 'Mind the tide.', options: [], ended: false }));
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await keeperDrawn(page);
  await clickHotspot(page, /keeper/i);
  await expect(page.getByRole('dialog')).toBeVisible({ timeout: 15_000 });
  // Well past its stay, it is still there, in the conversation.
  await page.waitForTimeout(6000);
  await expect(hotspot(page, /keeper/i)).toBeAttached();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: 'Leave' }).click();
  await expect(page.getByRole('dialog')).toBeHidden();
  await page.mouse.move(5, 5);
  await expect(hotspot(page, /keeper/i)).toHaveCount(0, { timeout: 30_000 });
});

test('A visit on an object', async ({ page }) => {
  // Requirement: Townsfolk come and go, checked. A visit's point off the room's 3D floor is refused by
  // the content or asset check, which names the file and the field.
  await serveBundle(
    page,
    'lighthouse',
    lighthouse((json) => {
      const keeper = json['content/rooms/jetty.json'].hotspots.find((h: { id: string }) => h.id === 'keeper');
      keeper.target.visit = { from: { x: 40, z: 40 } };
    }),
  );
  await page.goto(bundleUrl('lighthouse'));
  await expect(bundleProblem(page)).toContainText('rooms/jetty.json');
  await expect(bundleProblem(page)).toContainText('target.visit.from');
});

/** Counts, on window.decoded, each sound file the page's Web Audio decodes, by the bytes' length. */
async function countDecodes(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const decoded: number[] = [];
    Object.assign(window, { decoded });
    const decode = AudioContext.prototype.decodeAudioData;
    AudioContext.prototype.decodeAudioData = function (this: AudioContext, bytes: ArrayBuffer) {
      const length = bytes.byteLength;
      return decode.call(this, bytes).then((buffer) => {
        decoded.push(length);
        return buffer;
      });
    } as typeof decode;
  });
}

test('A room’s music', async ({ page }) => {
  test.slow(); // the walk up the road takes the cop's lines first
  // Requirement: Music and sound. Inside The Three Crows its jukebox plays, once the player has
  // clicked (browsers keep a page quiet until then); outside, where there is none, nothing does.
  await countDecodes(page);
  await startOutsidePub(page);
  await expect(game(page)).toHaveAttribute('data-music', '');
  const jukebox = page.waitForResponse((r) => r.url().endsWith('/sounds/music/pub-jukebox.ogg') && r.ok(), {
    timeout: 60_000,
  });
  await enterPub(page);
  await expect(game(page)).toHaveAttribute('data-music', 'music/pub-jukebox');
  const bytes = (await (await jukebox).body()).length;
  await expect.poll(() => page.evaluate(() => (window as unknown as { decoded: number[] }).decoded)).toContain(bytes);
});

test('Muting the game', async ({ page }) => {
  // Requirement: Muting. The mute button beside the full-screen button turns the
  // sound off and on, and the choice is kept for the next visit.
  await arrive(page);
  const mute = page.getByRole('button', { name: 'Mute', exact: true });
  await expect(mute).toHaveAttribute('aria-pressed', 'false');
  await mute.click();
  await expect(mute).toHaveAttribute('aria-pressed', 'true');
  await continueGame(page);
  await expect(page.getByRole('button', { name: 'Mute', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Mute', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Mute', exact: true })).toHaveAttribute('aria-pressed', 'false');
});

test('Serving, emptying and clearing a prop', async ({ page }) => {
  // Requirement: Props on places and states (#581, schema 1.45). A patrol picks up a prop at one
  // `place_<id>`, puts it down at another with `becomes`, it transitions through `half` to `empty`,
  // and a second patrol picks it up and puts it away.
  test.slow();
  const sceneGlb = glb({
    ...scene(),
    empties: [
      { name: 'place_hatch', at: [-1.5, 0.9, -2.5] },
      { name: 'place_table-1', at: [1.5, 0.8, -2.5] },
    ],
  });
  const json: Record<string, unknown> = {
    'content/worlds.json': { worlds: [{ id: 'w', name: 'World', start: 'bistro' }] },
    'content/items.json': { start: [], items: {} },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [
        { id: 'waitress', name: 'Waitress', model: 'character/waitress' },
        { id: 'busboy', name: 'Busboy', model: 'character/busboy' },
      ],
    },
    'content/objects.json': { objects: [{ id: 'plate', name: 'Plate', model: 'object/plate-of-stew' }] },
    'content/stats.json': { stats: [] },
    'content/acts.json': { acts: [{ id: 'one', name: 'Act 1', goals: [{ id: 'g', name: 'Goal' }] }] },
    'content/rooms/bistro.json': {
      model: 'scene/bistro',
      world: 'w',
      label: 'THE BISTRO',
      place: { verb: 'In', name: 'the bistro' },
      hint: 'Watch the tables.',
      start: { x: 0, z: -0.6 },
      walkable: [
        { x: -4, z: -4 },
        { x: 4, z: -4 },
        { x: 4, z: -0.3 },
        { x: -4, z: -0.3 },
      ],
      props: [{ object: 'plate', at: 'hatch' }],
      hotspots: [
        {
          id: 'board',
          name: 'Menu',
          verb: 'Look at',
          target: { node: 'board' },
          walkTo: { x: 1.5, z: -3.5 },
          interactions: [{ verb: 'look', effects: [{ say: 'Today: soup.' }] }],
        },
        {
          id: 'waitress',
          name: 'Waitress',
          verb: 'Talk to',
          target: {
            entity: 'waitress',
            at: { x: -2.0, z: -2.5 },
            patrol: {
              path: [
                { at: { x: -1.5, z: -2.5 }, pickUp: 'hatch' },
                { at: { x: 1.0, z: -2.5 }, putDown: { object: 'plate', at: 'table-1', becomes: 'empty', afterMs: 2000 } },
                { at: { x: -2.0, z: -2.5 } },
              ],
              pauseMs: 300,
            },
          },
          walkTo: { x: -2.0, z: -1.5 },
          interactions: [{ verb: 'look', effects: [{ say: 'Busy.' }] }],
        },
        {
          id: 'busboy',
          name: 'Busboy',
          verb: 'Talk to',
          target: {
            entity: 'busboy',
            at: { x: 3.2, z: -1.5 },
            patrol: {
              path: [
                { at: { x: 3.2, z: -3.2 } },
                { at: { x: 1.5, z: -2.5 }, pickUp: 'table-1' },
                { at: { x: 3.2, z: -1.5 }, putAway: true },
              ],
              pauseMs: 3500,
            },
          },
          walkTo: { x: 2.8, z: -1.2 },
          interactions: [{ verb: 'look', effects: [{ say: 'Clearing up.' }] }],
        },
      ],
    },
    'assets/models.json': {
      models: [
        { id: 'scene/bistro', kind: 'scene', model3d: { file: 'models/scenes/bistro.glb', placeholder: false } },
        { id: 'character/protagonist', kind: 'character', model3d: { file: 'models/characters/protagonist.glb', placeholder: false } },
        { id: 'character/waitress', kind: 'character', model3d: { file: 'models/characters/waitress.glb', placeholder: false } },
        { id: 'character/busboy', kind: 'character', model3d: { file: 'models/characters/busboy.glb', placeholder: false } },
        { id: 'object/plate-of-stew', kind: 'object', model3d: { file: 'models/objects/plate-of-stew.glb', placeholder: false } },
      ],
    },
  };
  const version = `${SUPPORTED_SCHEMA.major}.${SUPPORTED_SCHEMA.minor}`;
  const bistro: Bundle = {
    manifest: manifest('bistro', 'The Bistro', version, 'w', json),
    json,
    models: {
      'models/characters/protagonist.glb': 'models/characters/protagonist.glb',
      'models/characters/waitress.glb': 'models/characters/cop.glb',
      'models/characters/busboy.glb': 'models/characters/cop.glb',
      'models/objects/plate-of-stew.glb': 'models/objects/plate-of-stew.glb',
    },
  };
  await serveBundle(page, 'bistro', bistro);
  await page.route('**/models/scenes/bistro.glb', (route) =>
    route.fulfill({ body: Buffer.from(sceneGlb), contentType: 'model/gltf-binary' }),
  );

  const propsLog: string[] = [];
  await page.exposeFunction('recordProps', (value: string) => {
    if (propsLog.at(-1) !== value) propsLog.push(value);
  });
  await page.addInitScript(() => {
    const observe = () => {
      const el = document.querySelector('#game');
      if (!el) return;
      const report = () => (window as unknown as { recordProps: (v: string) => void }).recordProps(el.getAttribute('data-props') ?? '');
      new MutationObserver(report).observe(el, { attributes: true, attributeFilter: ['data-props'] });
    };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', observe);
    else observe();
  });

  await page.goto(bundleUrl('bistro'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'bistro');

  // Wait until the full lifecycle has played: hatch:plate-of-stew:full -> table-1:plate-of-stew:full -> half -> empty -> cleared.
  await expect
    .poll(
      () => {
        const iHatch = propsLog.indexOf('hatch:plate-of-stew:full');
        const iFull = propsLog.indexOf('table-1:plate-of-stew:full', Math.max(0, iHatch));
        const iHalf = propsLog.indexOf('table-1:plate-of-stew:half', Math.max(0, iFull));
        const iEmpty = propsLog.indexOf('table-1:plate-of-stew:empty', Math.max(0, iHalf));
        const iCleared = propsLog.indexOf('', Math.max(0, iEmpty));
        return iHatch >= 0 && iFull > iHatch && iHalf > iFull && iEmpty > iHalf && iCleared > iEmpty;
      },
      { timeout: 30_000 },
    )
    .toBe(true);
});

test('Hotspot shown by onStart has a button over its model', async ({ page }) => {
  // Requirement: Hotspots (#596). A hotspot shown during a room's onStart (such as empty glasses
  // appearing after a closing-time close-up) SHALL have its DOM button laid out over its 3D model
  // once the room finishes entering, not stuck at stale off-screen or close-up bounds.
  test.slow();
  const bundle = lighthouse((json) => {
    json['content/objects.json'].objects.push({ id: 'empty-glass', name: 'Empty glass', model: 'object/empty-glass' });
    json['assets/models.json'].models.push({
      id: 'object/empty-glass',
      kind: 'object',
      model3d: { file: 'models/objects/empty-glass.glb', placeholder: false },
    });
    const room = json['content/rooms/jetty.json'];
    room.hotspots.push({
      id: 'empty-glass',
      name: 'Empty glass',
      verb: 'Pick up',
      target: { entity: 'empty-glass', at: { x: 0.4, z: -1.5 } },
      walkTo: { x: 0.4, z: -1.0 },
      presentWhen: [{ flag: 'closing-started' }],
      interactions: [{ verb: 'pickup', effects: [{ say: 'Got the empty glass.' }] }],
    });
    room.onStart = [
      {
        when: [{ not: { flag: 'closing-started' } }],
        effects: [
          { say: 'Closing time already.' },
          { say: 'Grab that empty glass.', by: 'keeper' },
          { set: 'closing-started', to: true },
        ],
      },
    ];
  });
  bundle.models['models/objects/empty-glass.glb'] = 'models/objects/empty-glass.glb';
  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  // Wait for the onStart exchange to begin (triggering a close-up on the keeper), then finish it.
  await expect(game(page)).not.toHaveAttribute('data-say', '', { timeout: 15_000 });
  await skipLines(page);
  await expect(game(page)).toHaveAttribute('data-close-up', '', { timeout: 15_000 });

  // The newly shown hotspot's button must be visible inside the canvas and placed over its 3D model.
  const glassButton = hotspot(page, /empty glass/i);
  await expect(glassButton).toBeVisible({ timeout: 15_000 });
  const canvasBox = (await page.locator('#game canvas').boundingBox())!;
  const box = (await glassButton.boundingBox())!;
  expect(box.x).toBeGreaterThanOrEqual(canvasBox.x);
  expect(box.y).toBeGreaterThanOrEqual(canvasBox.y);
  expect(box.x + box.width).toBeLessThanOrEqual(canvasBox.x + canvasBox.width);
  expect(box.y + box.height).toBeLessThanOrEqual(canvasBox.y + canvasBox.height);

  // Moving the pointer to the button's centre must hover the 3D model itself, and clicking activates it.
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await expect(game(page)).toHaveAttribute('data-hover', /empty glass/i, { timeout: 10_000 });
  await clickHotspot(page, /empty glass/i);
  await expect(game(page)).toHaveAttribute('data-say', 'Got the empty glass.', { timeout: 15_000 });
});

test('Clicks on a static target win over a passing patroller', async ({ page }) => {
  // Requirement: Hotspots (#596). When a patrolling character walks past a static target, clicking
  // the static target SHALL pick it instead of the passing patroller; clicking the patroller on its
  // own body away from the static target SHALL still pick the patroller.
  test.slow();
  const bundle = lighthouse((json) => {
    json['content/characters.json'].characters.push({ id: 'singer', name: 'Singer', model: 'character/singer' });
    json['assets/models.json'].models.push({
      id: 'character/singer',
      kind: 'character',
      model3d: { file: 'models/characters/singer.glb', placeholder: false },
    });
    const room = json['content/rooms/jetty.json'];
    room.hotspots = [
      {
        id: 'singer',
        name: 'Singer',
        verb: 'Talk to',
        target: { entity: 'singer', at: { x: 0.6, z: -2.1 } },
        walkTo: { x: 0.6, z: -1.4 },
        interactions: [{ verb: 'talk', effects: [{ say: 'You clicked the singer.' }] }],
      },
      {
        id: 'keeper',
        name: 'Keeper',
        verb: 'Talk to',
        target: {
          entity: 'keeper',
          at: { x: -0.6, z: -0.9 },
          patrol: { path: [{ x: 1.8, z: -0.9 }], pauseMs: 200 },
        },
        walkTo: { x: -0.6, z: -0.5 },
        interactions: [{ verb: 'talk', effects: [{ say: 'You clicked the patroller.' }] }],
      },
    ];
  });
  bundle.models['models/characters/singer.glb'] = 'models/characters/bartender.glb';
  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');

  await expect.poll(() => hotspot(page, /singer/i).boundingBox(), { timeout: 20_000 }).not.toBeNull();
  const singerBox = (await hotspot(page, /singer/i).boundingBox())!;
  const singerCentre = { x: singerBox.x + singerBox.width / 2, y: singerBox.y + singerBox.height / 2 };

  // Wait until the patrolling keeper walks directly in front of the singer.
  await expect
    .poll(
      async () => {
        const k = await hotspot(page, /keeper/i).boundingBox();
        return k !== null && k.x <= singerCentre.x && singerCentre.x <= k.x + k.width;
      },
      { timeout: 20_000, intervals: [50] },
    )
    .toBe(true);

  // Clicking the singer while the keeper walks past in front must pick the singer, not the keeper.
  await page.mouse.click(singerCentre.x, singerCentre.y);
  await expect(game(page)).toHaveAttribute('data-say', 'You clicked the singer.', { timeout: 15_000 });

  // Wait until the keeper walks clear of the singer, then clicking the keeper's own body picks it.
  await skipLines(page);
  await expect
    .poll(
      async () => {
        const k = await hotspot(page, /keeper/i).boundingBox();
        return k !== null && (k.x + k.width < singerBox.x - 10 || k.x > singerBox.x + singerBox.width + 10);
      },
      { timeout: 20_000, intervals: [100] },
    )
    .toBe(true);
  await clickHotspot(page, /keeper/i);
  await expect(game(page)).toHaveAttribute('data-say', 'You clicked the patroller.', { timeout: 15_000 });
});

test('Conditional room props toggle on presentWhen and seated extras play drink over sit', async ({ page }) => {
  // Requirement: Props on places and states (presentWhen) & Sitting and poses (seated clips, schema 1.56, #598).
  test.slow();
  const json: Record<string, unknown> = {
    'content/worlds.json': { worlds: [{ id: 'w', name: 'World', start: 'pub' }] },
    'content/items.json': { start: [], items: {} },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [{ id: 'regular', name: 'Regular', model: 'character/regular' }],
    },
    'content/objects.json': { objects: [{ id: 'pint', name: 'Pint', model: 'object/pint' }] },
    'content/stats.json': { stats: [] },
    'content/acts.json': { acts: [{ id: '1', name: 'Act 1', goals: [{ id: 'g', name: 'Goal' }] }] },
    'content/rooms/pub.json': {
      world: 'w',
      model: 'scene/pub',
      label: 'THE THREE CROWS',
      place: { verb: 'Inside', name: 'The Three Crows' },
      hint: 'Closing time soon.',
      start: { x: -2.0, z: -0.6 },
      walkable: [
        { x: -3.8, z: -1.9 },
        { x: 3.8, z: -1.9 },
        { x: 3.2, z: 0 },
        { x: -3.2, z: 0 },
      ],
      props: [
        { object: 'pint', at: 'banquette-1', state: 'full', presentWhen: [{ not: { flag: 'closing' } }] },
        { object: 'pint', at: 'banquette-1', state: 'empty', presentWhen: [{ flag: 'closing' }] },
        { object: 'pint', at: 'banquette-2', state: 'full', presentWhen: [{ not: { flag: 'closing' } }] },
      ],
      hotspots: [
        {
          id: 'door',
          name: 'Last orders',
          verb: 'Call',
          target: { node: 'door' },
          walkTo: { x: -3.2, z: -1.4 },
          interactions: [{ verb: 'look', effects: [{ set: 'closing', to: true }, { say: 'Closing up.' }] }],
        },
        {
          id: 'regular',
          name: 'Regular',
          verb: 'Look at',
          target: { entity: 'regular', at: { x: -2.6, z: -3.1 }, seat: 'banquette-1', pose: 'drink' },
          walkTo: { x: -2.3, z: -1.8 },
          interactions: [{ verb: 'look', effects: [{ say: 'Sipping quietly.' }] }],
        },
      ],
    },
    'assets/models.json': {
      models: [
        { id: 'scene/pub', kind: 'scene', model3d: { file: 'models/scenes/pub.glb', placeholder: false } },
        { id: 'character/protagonist', kind: 'character', model3d: { file: 'models/characters/protagonist.glb', placeholder: false } },
        { id: 'character/regular', kind: 'character', model3d: { file: 'models/characters/regular.glb', placeholder: false } },
        { id: 'object/pint', kind: 'object', model3d: { file: 'models/objects/pint.glb', placeholder: false } },
      ],
    },
  };
  const version = `${SUPPORTED_SCHEMA.major}.${SUPPORTED_SCHEMA.minor}`;
  const closingPub: Bundle = {
    manifest: manifest('closing-pub', 'Closing Pub', version, 'w', json),
    json,
    models: {
      'models/scenes/pub.glb': 'models/scenes/pub.glb',
      'models/characters/protagonist.glb': 'models/characters/protagonist.glb',
      'models/characters/regular.glb': 'models/characters/extra-leek.glb',
      'models/objects/pint.glb': 'models/objects/pint.glb',
    },
  };
  await serveBundle(page, 'closing-pub', closingPub);
  await page.goto(bundleUrl('closing-pub'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');

  // Seated regular loops `drink` over `sit`, and both full pints appear before closing.
  await expect(game(page)).toHaveAttribute('data-clips', /\bregular:sit\+drink\b/, { timeout: 15_000 });
  await expect(game(page)).toHaveAttribute(
    'data-props',
    'banquette-1:pint:full banquette-2:pint:full',
    { timeout: 15_000 },
  );

  // Triggering `closing = true` swaps banquette-1 to empty and removes banquette-2.
  await clickHotspot(page, /last orders/i);
  await expect(game(page)).toHaveAttribute('data-say', 'Closing up.', { timeout: 15_000 });
  await expect(game(page)).toHaveAttribute('data-props', 'banquette-1:pint:empty', { timeout: 15_000 });
});

test('The bathroom bin is too full for the mess', async ({ page }) => {
  // Requirement: Hotspots. The bathroom's pedal bin can be pointed at and used, but it is crammed
  // full: the mess the cat gathers up has to go somewhere else.
  await seedSave(page, {
    room: 'bathroom',
    act: '1',
    goals: content.act1Goals.slice(0, 1),
    stats: content.newStats,
    inventory: { items: ['guitar', 'bathroom-mess'], pickedUp: [] },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'bathroom');
  const bin = hotspotIn('bathroom', 'bin');
  const binName = hotspotNamed('bathroom', 'bin');
  const messName = itemNamed('bathroom-mess');
  const binLookLine = linesOf((bin.interactions as { verb: string }[]).find((i) => i.verb === 'look'))[0]!;
  const binUseLine = linesOf((bin.interactions as { item?: string }[]).find((i) => i.item === 'bathroom-mess'))[0]!;
  await clickHotspot(page, binName);
  await expect(game(page)).toHaveAttribute('data-say', binLookLine, { timeout: 15_000 });
  await useItemOn(page, messName, binName);
  await expect(game(page)).toHaveAttribute('data-say', binUseLine, { timeout: 15_000 });
  await expect(inventoryItem(page, messName)).toBeAttached();
});

test('Overhearing two regulars', async ({ page }) => {
  // Requirement: Overheard chatter. Two regulars at a table say their lines in turn as the cat
  // walks near, and nothing while he is across the pub.
  test.slow();
  const lines = ['That cat was in the Holding Pen again.', 'I paid good money to leave.'];
  const heard: string[] = [];
  await page.exposeFunction('heard', (line: string) => heard.push(line));
  await page.addInitScript(() => {
    new MutationObserver(() => {
      const line = document.querySelector('#game')?.getAttribute('data-say');
      if (line) (window as unknown as { heard: (l: string) => void }).heard(line);
    }).observe(document, { attributes: true, subtree: true, attributeFilter: ['data-say'] });
  });
  await page.goto(
    draftUrl({ room: 'pub' }, (files) => {
      const pub = files['content/rooms/pub.json'];
      delete pub.onStart;
      pub.start = { x: 4.5, z: -0.6 };
      pub.chatter = [
        {
          id: 'pen',
          between: ['pub-regular-badger', 'pub-regular-fox'],
          lines: [
            { by: 'pub-regular-badger', say: lines[0] },
            { by: 'pub-regular-fox', say: lines[1] },
          ],
        },
      ];
    }),
  );
  await expect(game(page)).toHaveAttribute('data-scene', 'pub', { timeout: 20_000 });
  await page.waitForTimeout(1_500);
  expect(heard.filter((line) => lines.includes(line))).toEqual([]);

  const x = async () => Number((await game(page).getAttribute('data-player'))?.split(',')[0]);
  await page.keyboard.down('ArrowLeft');
  await expect.poll(x, { timeout: 30_000 }).toBeLessThan(1.5);
  await page.keyboard.up('ArrowLeft');
  await expect.poll(() => heard.filter((line) => lines.includes(line)), { timeout: 20_000 }).toEqual(lines);
});
