import { readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { deflateRawSync, inflateSync } from 'node:zlib';
import type { Locator, Page, Route } from '@playwright/test';
import { seenAt } from '../../src/assets/contract';
import { type Glb, readGlb } from '../../src/assets/glb';
import { toMetres } from '../../src/assets/metres';
import type { Model } from '../../src/assets/registry';
import type { DialogueTurn, SaveGame, World } from '../../src/domain';
import { SUPPORTED_SCHEMA } from '../../src/content/manifest';
import { PROTAGONIST } from '../../src/content/protagonist';

import { expect, SAVE_KEY } from './fixtures';

/** The story's content (authored in Annie), read as the game's files. */
const contentFile = (path: string) =>
  JSON.parse(readFileSync(fileURLToPath(new URL(`../../src/content/${path}`, import.meta.url)), 'utf8'));
/** The scene model of each of Tune Story's rooms, read from its file (null for a room the game hasn't). */
const scenes = new Map<string, Glb | null>();

function sceneOf(room: string): Glb | null {
  if (!scenes.has(room)) {
    const model = contentFile(`rooms/${room}.json`).model as string;
    const registry = readJson(new URL('../../src/assets/models.json', import.meta.url)) as { models: Model[] };
    const file = registry.models.find((m) => m.id === model)?.model3d.file;
    scenes.set(room, file ? readGlb(new Uint8Array(readFileSync(new URL(`../../public/${file}`, import.meta.url)))) : null);
  }
  return scenes.get(room) ?? null;
}

/**
 * A point of the scene of one of Tune Story's rooms, in scene pixels, written as that room writes
 * its floor points: as it is in scene pixels, and in metres (#233) where cam_main sees the ground
 * through it, to the centimetre, as the content was converted. For a fixture laid out on that room.
 */
export function asRoomWrites(room: string, pixel: { x: number; y: number }): { x: number; y: number } | { x: number; z: number } {
  if (!inMetres(room)) return pixel;
  const glb = sceneOf(room);
  const converted = glb && toMetres(glb, pixel);
  if (!converted) throw new Error(`can't put (${pixel.x}, ${pixel.y}) on ${room}'s ground`);
  return converted.at;
}

/** A floor point as #game's data-moved and data-player write it: whole pixels, or metres to the centimetre. */
export function mirrored(at: { x: number; y: number } | { x: number; z: number }): string {
  if (!('z' in at)) return `${Math.round(at.x)},${Math.round(at.y)}`;
  const cm = (n: number) => String(Math.round(n * 100) / 100);
  return `${cm(at.x)},${cm(at.z)}`;
}

const items = contentFile('items.json');
const coachStation = contentFile('rooms/coach-station.json');
const musicShop = contentFile('rooms/music-shop.json');
const highStreet = contentFile('rooms/high-street.json');
const acts = contentFile('acts.json');
/** A character's name in the content (the e2e saves have heard every name). */
const characterNamed = (id: string): string =>
  (contentFile('characters.json').characters as { id: string; name: string }[]).find((c) => c.id === id)!.name;

interface GoalData {
  id: string;
  name: string;
  goals?: GoalData[];
}

/** Every goal in acts.json, depth first. */
const allGoals: GoalData[] = (function walk(goals: GoalData[]): GoalData[] {
  return goals.flatMap((goal) => [goal, ...walk(goal.goals ?? [])]);
})(acts.acts.flatMap((act: { goals?: GoalData[] }) => act.goals ?? []));

type Json = Record<string, any>;

function found<T>(it: T | undefined, what: string): T {
  if (it === undefined) throw new Error(`The story has no ${what}`);
  return it;
}

const matches = (value: unknown, part: unknown): boolean =>
  typeof part === 'object' && part !== null
    ? typeof value === 'object' && value !== null && Object.entries(part).every(([k, v]) => matches((value as Json)[k], v))
    : value === part;

/** A room's content file, read from frontend/src/content/rooms/<room>.json. */
export const roomData = (room: string): Json => contentFile(`rooms/${room}.json`);

/** A room's hint text, read from its content file. */
export const roomHint = (room: string): string => found(roomData(room).hint, `hint in room ${room}`);

/** A hotspot in `room`, by id. */
export const hotspotIn = (room: string, id: string): Json =>
  found((roomData(room).hotspots as Json[]).find((h) => h.id === id), `hotspot ${room}/${id}`);

/** A hotspot's name in `room`, by id. */
export const hotspotText = (room: string, id: string): string => hotspotIn(room, id).name as string;

/** A hotspot's name in `room`, by id, as a whole-name pattern. */
export const hotspotNamed = (room: string, id: string): RegExp => named(hotspotText(room, id));

/** An item's entry in items.json, by id. */
export const itemIn = (id: string): Json => found(items.items[id], `item ${id}`);

/** An item's name in items.json, by id. */
export const itemText = (id: string): string => itemIn(id).name as string;

/** An item's name in items.json, by id, as a whole-name pattern. */
export const itemNamed = (id: string): RegExp => named(itemText(id));

/** A world's entry in worlds.json, by id. */
export const worldIn = (id: string): Json =>
  found((contentFile('worlds.json').worlds as Json[]).find((w) => w.id === id), `world ${id}`);

/** A character's entry in characters.json, by id. */
export const characterIn = (id: string): Json =>
  found((contentFile('characters.json').characters as Json[]).find((c) => c.id === id), `character ${id}`);

/** A character's name (or stranger description, when present) as a pattern. */
export const characterPattern = (id: string): RegExp => {
  const c = characterIn(id);
  const parts = [c.name, ...(c.stranger ? [c.stranger] : [])].map((s: string) =>
    s.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&'),
  );
  return new RegExp(`^(${parts.join('|')})$`, 'i');
};

/** Escapes `text` for a case-insensitive RegExp match. */
export const asPattern = (text: string): RegExp => new RegExp(text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i');

/** The first `{ prompt, options }` effect in a content object. */
export function promptOf(part: unknown): { prompt: string; options: { text: string; effects?: Json[] }[] } {
  const find = (value: unknown): { prompt: string; options: { text: string; effects?: Json[] }[] } | undefined => {
    if (typeof value !== 'object' || value === null) return undefined;
    if (Array.isArray(value)) {
      for (const item of value) {
        const hit = find(item);
        if (hit) return hit;
      }
      return undefined;
    }
    const obj = value as Json;
    if (typeof obj.prompt === 'string' && Array.isArray(obj.options)) return obj as { prompt: string; options: { text: string; effects?: Json[] }[] };
    for (const v of Object.values(obj)) {
      const hit = find(v);
      if (hit) return hit;
    }
    return undefined;
  };
  return found(find(part), `prompt in ${JSON.stringify(part)?.slice(0, 200)}`);
}

/** A trigger of `character` in characters.json, by id. */
export const triggerIn = (character: string, id: string): Json =>
  found((characterIn(character).triggers as Json[] | undefined)?.find((t) => t.id === id), `trigger ${character}/${id}`);

/** A knowledge entry in knowledge.json, by id. */
export const knowledgeIn = (id: string): Json =>
  found((contentFile('knowledge.json').knowledge as Json[]).find((k) => k.id === id), `knowledge ${id}`);

/** A memory's display name in knowledge.json, by id, as a whole-name pattern. */
export const memoryNamed = (id: string): RegExp => named(found(knowledgeIn(id).memory?.name, `memory ${id}`));

/** The first of `list` (interactions, onStart, onUse) with each of `parts` among its `when` conditions and `effects`. */
export function having(list: readonly Json[] | undefined, ...parts: readonly object[]): Json {
  return found(
    list?.find((it) => parts.every((part) => [...(it.when ?? []), ...(it.effects ?? [])].some((e) => matches(e, part)))),
    `entry with ${JSON.stringify(parts)}`,
  );
}

/** Every `say` and `caption` string in a content object, in order. */
export function linesOf(part: unknown): string[] {
  const collect = (value: unknown): string[] => {
    if (typeof value !== 'object' || value === null) return [];
    if (Array.isArray(value)) return value.flatMap(collect);
    return Object.entries(value).flatMap(([key, v]) =>
      (key === 'say' || key === 'caption') && typeof v === 'string'
        ? [v.replaceAll('{protagonist}', PROTAGONIST.name)]
        : collect(v),
    );
  };
  const lines = collect(part);
  found(lines[0], `line in ${JSON.stringify(part)?.slice(0, 200)}`);
  return lines;
}

/** The text of a written conversation's choice option leading to `next` (null ends the chat), as a pattern. */
export function choiceText(conversationId: string, next: string | null, nodeId?: string): RegExp {
  const nodes = (contentFile(`conversations/${conversationId}.json`).nodes as Json[]).filter(
    (n) => n.type === 'choice' && (nodeId === undefined || n.id === nodeId),
  );
  const option = nodes.flatMap((n) => n.options as Json[]).find((o) => o.next === next);
  const text = found(option?.text as string | undefined, `choice to ${JSON.stringify(next)} in ${conversationId}`);
  return new RegExp(text.replaceAll('{protagonist}', PROTAGONIST.name).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'i');
}

/** A node in a written conversation, by id. */
export function nodeIn(conversationId: string, nodeId: string): Json {
  return found(
    (contentFile(`conversations/${conversationId}.json`).nodes as Json[]).find((n) => n.id === nodeId),
    `node ${nodeId} in ${conversationId}`,
  );
}

/** The text of a line node in a written conversation. */
export function nodeLine(conversationId: string, nodeId: string): string {
  return found(nodeIn(conversationId, nodeId).text as string | undefined, `line node ${nodeId} in ${conversationId}`).replaceAll(
    '{protagonist}',
    PROTAGONIST.name,
  );
}

/** Picks a reply of a written conversation by its target node id (null ends the chat). */
export async function pickNext(page: Page, conversationId: string, next: string | null, nodeId?: string): Promise<void> {
  await pick(page, choiceText(conversationId, next, nodeId));
}

/**
 * The public interface the acceptance tests for spec change #1 play the game through
 * (CLAUDE.md, "Acceptance tests"). Rooms are drawn on a canvas, so what the canvas
 * shows is mirrored on the #game container, the way `data-scene` already is:
 *
 *   data-scene   the room id that is showing
 *   data-player  "x,y": where the player character stands, in scene pixels (1280 x 640)
 *   data-hover   the name of the hotspot under the pointer, empty when there is none
 *   data-say     the line being said, by the cat or anyone else, in turn; empty when silent
 *   data-world   the world that is showing: street, online or dream
 *   data-act     the act being played
 *   data-cue     on while a cutscene holds the player's input, off otherwise
 *   data-moved   the room's entities `move` effects placed, "hotspot:x,y" each, where they are going
 *
 * Hotspots, inventory items, the world switcher, career stats, the act's goals and the
 * conversation panel are DOM with roles and names, so a player with a keyboard or a screen
 * reader can play too.
 *
 * The room attributes (data-scene, data-player, data-hover, data-say) and the Hotspots group
 * are built (#4), the Inventory list (#5), data-world and the Worlds switcher (#9), the
 * conversation dialog (#8), and data-act, the Career stats and the Goals (#11). The issue that
 * builds a piece may settle on a different selector or content name: change it here, in one
 * place, in the PR that removes the test's expected-to-fail marker.
 *
 * Spec change #141 (bundle loading, built in #143) adds how a game is chosen:
 * `?bundle=<manifest path>` plays the bundle that manifest names, same-origin, and with no
 * parameter the build's own content plays as before. A published bundle lives in
 * frontend/public/bundles/<game>/. A bundle the game refuses, or a save from another game, is
 * explained in an alert on the title screen. The bundle's layout, its manifest's fields and the
 * supported schema version are below, with serveBundle.
 */

/** Content the tests rely on: the opening rooms and Act 1, the Three Crows' conditions (#4, #5, #11, #71, #116). */
/** A name from the content, as a whole-name pattern: the story's names come from Annie. */
const named = (name: string): RegExp => new RegExp(`^${name.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`, 'i');

export const content = {
  /** Where a new game starts, once the Arrival has played: the coach station (#116). */
  coachStation: 'coach-station',
  /** Outside The Three Crows, up the road from the coach station. */
  opening: 'opening',
  /** The coach of the Arrival, in the coach station only while it stands at its bay. */
  coach: hotspotNamed('coach-station', 'coach'),
  mapStand: hotspotNamed('coach-station', 'map-stand'),
  departures: hotspotNamed('coach-station', 'board'),
  /** The coach station's way out: it opens the map, the only way between the outdoor places. */
  wayOut: hotspotNamed('coach-station', 'road'),
  /** The map item, and the room using it opens, with its marked places and the way to close it. */
  mapItem: itemNamed('map'),
  map: 'map',
  places: {
    coachStation: hotspotNamed('map', 'coach-station'),
    pub: hotspotNamed('map', 'pub'),
    highStreet: hotspotNamed('map', 'high-street'),
    cityHall: hotspotNamed('map', 'mayors-office'),
  },
  pubInterior: /pub/,
  pubDoor: new RegExp(
    `^(${[hotspotText('opening', 'door'), hotspotText('pub', 'door'), hotspotText('music-shop', 'door')]
      .map((s) => s.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
      .join('|')})$`,
    'i',
  ),
  /** City Hall's grand door in to the Mayor, its own door out, and the Mayor's door back to it. */
  mayorsDoor: hotspotNamed('city-hall', 'mayors-door'),
  cityHallExit: hotspotNamed('city-hall', 'door'),
  backToCityHall: hotspotNamed('mayors-office', 'door'),
  /** A thing to look at: the departures board in the coach station, the chalkboard outside the pub. */
  board: new RegExp(`${hotspotIn('coach-station', 'board').name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}|${hotspotIn('opening', 'board').name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`, 'i'),
  /** The beetroot cop outside the coach station: the first character to talk to. */
  cop: named(characterNamed('cop')),
  /** The High Street's room id, and the music shop's. */
  highStreet: 'high-street',
  musicShopRoom: 'music-shop',
  /** The Song Master's flyer, pinned on the Co-op's noticeboard: something the cat can pick up. */
  lessonFlyer: itemNamed('lesson-flyer'),
  /** The Co-op on the High Street, its room id, and its noticeboard, where the flyer is pinned. */
  coOp: hotspotNamed('high-street', 'co-op-door'),
  coOpRoom: 'co-op',
  noticeboard: hotspotNamed('co-op', 'noticeboard'),
  intercom: hotspotNamed('high-street', 'intercom'),
  // Just a door until the lesson flyer names whose it is.
  flatDoor: new RegExp(
    `^(${[hotspotIn('high-street', 'flat-door').name, ...((hotspotIn('high-street', 'flat-door').names ?? []).map((n: { name: string }) => n.name))]
      .map((s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
      .join('|')})$`,
    'i',
  ),
  songMaster: named(characterNamed('song-master')),
  musicShop: hotspotNamed('high-street', 'shop'),
  strings: named(musicShop.hotspots.find((h: { id: string }) => h.id === 'strings').name),
  shopOwner: named(musicShop.hotspots.find((h: { id: string }) => h.id === 'shop-owner').name),
  /** The last pack of strings on the music shop's rack, which the dog buys. */
  lastString: named(musicShop.hotspots.find((h: { id: string }) => h.id === 'last-string').name),
  mayor: named(characterNamed('mayor')),
  brokenGuitar: itemNamed('broken-guitar'),
  maneString: named(items.items['mane-string'].name),
  /** What Mr P. Ano gives for the broken guitar left with him to mend. */
  repairTicket: named(items.items['repair-ticket'].name),
  /** The Song Master's own song, given at the lesson: played to Edgar Allan Caw as the cat's own. */
  masterSong: named(items.items['master-song'].name),
  mayorsApproval: named(items.items['mayors-approval'].name),
  /** The guitar Mr P. Ano mends with the mane string: a working guitar. */
  guitar: itemNamed('guitar'),
  ownSong: itemNamed('own-song'),
  /** The bartender in the pub interior: she lets slip what she knows as the cat chats. */
  bartender: new RegExp(`bartender|${characterNamed('bartender')}|${(characterIn('bartender').stranger ?? '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`, 'i'),
  /** The Three Crows behind the bar, in the order of their conditions. */
  sherylCaw: named(characterNamed('sheryl-caw')),
  secondCrow: named(characterNamed('second-crow')),
  thirdCrow: named(characterNamed('third-crow')),
  wallOfFame: hotspotNamed('pub', 'fame'),
  /** In the dream once the dog has sung the Song Master's song in the Holding Pen: the cat writes his own. */
  dreamSong: named(contentFile('rooms/dream.json').hotspots.find((h: { id: string }) => h.id === 'stolen-song').name),
  /**
   * The Act 1 goal Russell Caw's condition is under: the bartender conversation reaches its one
   * child, "lives-here", and with it this goal, which folds its child away in the goals panel.
   */
  livesHereGoal: goalNamed('convince-russell'),
  /** The Song Master's door's line while the cat hasn't been invited up. */
  flatDoorLocked: highStreet.hotspots
    .find((h: { id: string }) => h.id === 'flat-door')
    .interactions.find((i: { when?: unknown }) => !i.when).effects[0].say as string,
  /**
   * Goal ids of Act 1, in the order the story reaches them: its tree's reached goals once the
   * crows have been met and all but the working guitar won over, each parent after its children
   * (a save lists them; the climb to a parent runs only when a goal is reached in play).
   */
  act1Goals: ['arrival', 'go-crows', 'meet-crows', 'shop-mend', 'new-string', 'fix-guitar', 'own-song', 'convince-edgar', 'lives-here', 'convince-russell'],
  /** Act 1's hidden goals a save shows once the cat has met the crows. */
  act1Added: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
  /** The career stats of a new game. */
  newStats: { followers: 0, musicians: 0, practice: 0, instruments: 1 },
  /** A walkable spot on the pavement outside the pub, and in the coach station, in scene pixels. */
  pavement: { x: 900, y: 585 },
  /** Where the player stands on coming into the pub, just inside its street door. */
  pubEntrance: { x: 250, y: 585 },
  /** Where the player stands on coming out of the pub, in front of its door. */
  outsidePub: { x: 705, y: 590 },
};

/** A goal's name, read from the content. */
export function goalText(id: string): string {
  const foundGoal = allGoals.find((goal) => goal.id === id);
  if (!foundGoal) throw new Error(`no goal ${id}`);
  return foundGoal.name;
}

/** A goal's name, read from the content, as a whole-name pattern. */
export function goalNamed(id: string): RegExp {
  return named(goalText(id));
}

export const game = (page: Page): Locator => page.locator('#game');
export const hotspot = (page: Page, name: string | RegExp): Locator =>
  page.getByRole('group', { name: 'Hotspots' }).getByRole('button', { name });
/**
 * The items carried: the list in the inventory panel, found whether the bag has it open or not.
 * A carried item is attached (`toBeAttached`), not visible, until the bag is opened: open it and
 * click one with `clickItem`.
 */
export const inventory = (page: Page): Locator =>
  page.getByRole('list', { name: 'Inventory', includeHidden: true });
export const inventoryItem = (page: Page, name: string | RegExp): Locator =>
  // The item itself, not the "Use <item> on…" or "Inspect <item>" secondary buttons under it.
  inventory(page)
    .getByRole('button', { name, includeHidden: true })
    .and(page.locator(':not(.inventory-use-on):not(.inventory-inspect)'));
/** The bag on the UI bar, which opens and closes the inventory panel. */
export const bag = (page: Page): Locator => page.getByRole('button', { name: /^Inventory/ });

/**
 * Opens the inventory panel with the bag, unless it is open. The bag can't be pressed while a
 * conversation or a cutscene's chat holds the input: it is pressed again until the panel opens.
 */
export async function openInventory(page: Page): Promise<void> {
  await expect(async () => {
    if ((await bag(page).getAttribute('aria-expanded')) !== 'true') await bag(page).click({ timeout: 15_000 });
    await expect(inventory(page)).toBeVisible({ timeout: 5_000 });
  }).toPass({ timeout: 40_000 });
}

/** Clicks an inventory item: opens the bag, then clicks it, which closes the panel again. */
export async function clickItem(page: Page, name: string | RegExp): Promise<void> {
  await openInventory(page);
  await inventoryItem(page, name).click();
}

/** Taps an inventory item on a touch screen: taps the bag open, then the item. */
export async function tapItem(page: Page, name: string | RegExp): Promise<void> {
  await tapBagOpen(page);
  await inventoryItem(page, name).tap();
}

async function tapBagOpen(page: Page): Promise<void> {
  await expect(async () => {
    if ((await bag(page).getAttribute('aria-expanded')) !== 'true') await bag(page).tap({ timeout: 15_000 });
    await expect(inventory(page)).toBeVisible({ timeout: 5_000 });
  }).toPass({ timeout: 40_000 });
}

/**
 * The "Use on…" button under an item with a use of its own (the map): it holds the item, to use
 * on a hotspot or a character, where a click on the item itself would use it on its own.
 */
export const useOnButton = (page: Page, name: string | RegExp): Locator =>
  inventoryItem(page, name).locator('xpath=..').locator('.inventory-use-on');

/**
 * Holds an inventory item, to use on something: opens the bag, then clicks (or taps) the item's
 * "Use on…" button if it has a use of its own (the map), or else the item.
 */
export async function holdItem(page: Page, name: string | RegExp, by: 'click' | 'tap' = 'click'): Promise<void> {
  if (by === 'tap') await tapBagOpen(page);
  else await openInventory(page);
  // In the bag before asking whether it has "Use on…": an item still being picked up (the cat
  // walking to it) has neither yet, and the item clicked once it arrives would be used on its own.
  await expect(inventoryItem(page, name)).toBeVisible({ timeout: 15_000 });
  const useOn = useOnButton(page, name);
  const target = (await useOn.count()) > 0 ? useOn : inventoryItem(page, name);
  await (by === 'tap' ? target.tap() : target.click());
  // When another carried item can combine with this one, the panel stays open; close it for room use.
  if (await inventory(page).isVisible()) await page.keyboard.press('Escape');
  await expect(inventory(page)).toBeHidden();
}
export const worlds = (page: Page): Locator => page.getByRole('navigation', { name: 'Worlds' });
export const stats = (page: Page): Locator => page.getByRole('list', { name: 'Career stats' });
/**
 * The current act's goals, each a checkbox that is checked once the goal is reached: also while
 * the panel is folded, as it folds by itself (progress spec, "The goals panel folds by itself").
 */
export const goal = (page: Page, name: string | RegExp): Locator =>
  page
    .getByRole('list', { name: 'Goals', includeHidden: true })
    .getByRole('checkbox', { name, includeHidden: true });
export const conversation = (page: Page): Locator => page.getByRole('dialog');

/**
 * Waits until the current act has reached `id`: read from #game's data-goals, as the panel ticks a
 * reached goal only for a moment before it fades.
 */
export async function expectReached(page: Page, id: string): Promise<void> {
  await expect(game(page)).toHaveAttribute('data-goals', new RegExp(`(^| )${id}( |$)`), { timeout: 15_000 });
}

/** The scene model of the room a new game starts in, the coach station, which the renderer draws it from (models spec). */
export const startSceneModel = '/models/scenes/coach-station.glb';

/** The scene model of the room outside The Three Crows. */
export const openingSceneModel = '/models/scenes/opening.glb';

/** The protagonist's model, which the renderer draws the player with in every room. */
export const playerModel = '/models/characters/protagonist.glb';

/** The Arrival: the coach station's start that marks the cat arrived (Act 3's return is another). */
const arrival: { effects: { say?: unknown; move?: unknown; set?: unknown }[] } = coachStation.onStart.find(
  (start: { effects: { set?: unknown }[] }) => start.effects.some((effect) => effect.set === 'arrived'),
);

/**
 * The Arrival's lines, in order: the player has control once the last has gone. They are the
 * story's (authored in Annie), read from the coach station's content, not copied here.
 */
export const ARRIVAL: readonly string[] = arrival.effects.flatMap((effect: { say?: unknown }) =>
  'say' in effect && typeof effect.say === 'string' ? [effect.say.replaceAll('{protagonist}', PROTAGONIST.name)] : [],
);

/** What the cop answers as the Arrival's chat with him opens: the written conversation's line it starts at. */
export const ARRIVAL_ANSWER: string = (() => {
  const chat = arrival.effects.find((effect) => 'converse' in effect) as unknown as { converse: string; at: string };
  return contentFile(`conversations/${chat.converse}.json`).nodes.find((n: { id: string }) => n.id === chat.at).text;
})();

/**
 * Where the Arrival's own scripted moves leave the player once it ends, regardless of any click
 * during it: its last move of the player, to the cop.
 */
export const ARRIVAL_END: { x: number; y: number } = scenePoint(
  'coach-station',
  ([...arrival.effects].reverse().find((effect) => effect.move === 'player') as { to: { x: number; z: number } }).to,
);

/**
 * The beet cop's first answer, off the coach: he names The Three Crows (the knowledge item
 * `crows-named`), which reaches finding out where musicians play and adds going there.
 */
const crowsNamed = (contentFile('knowledge.json') as { knowledge: { id: string; effects?: unknown[] }[] }).knowledge.find(
  (k) => k.id === 'crows-named',
)!;

/**
 * What the Arrival leaves behind, once the cop has named The Three Crows, read from their effects:
 * the goals they reach and add, the flags they set, and the name known.
 */
const arrivalEffects = [...arrival.effects, ...(crowsNamed.effects ?? [])] as {
  reachGoal?: string;
  addGoal?: string;
  set?: string;
  to?: boolean;
}[];
const ARRIVED: Pick<Save, 'goals' | 'addedGoals' | 'flags' | 'known'> = {
  goals: arrivalEffects.flatMap((effect) => (effect.reachGoal ? [effect.reachGoal] : [])),
  addedGoals: arrivalEffects.flatMap((effect) => (effect.addGoal ? [effect.addGoal] : [])),
  flags: Object.fromEntries(arrivalEffects.flatMap((effect) => (effect.set ? [[effect.set, effect.to ?? true]] : []))),
  known: [crowsNamed.id],
};

/**
 * Starts a new game, and waits in the coach station until the Arrival hands the player control.
 * The Arrival takes about half a minute: a test that calls this is `test.slow()`.
 */
export async function newGame(page: Page, url = '/'): Promise<void> {
  const requested: string[] = [];
  page.on('request', (request) => requested.push(new URL(request.url()).pathname));
  await page.goto(url);
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  await expect
    .poll(() => requested.some((path) => path.endsWith(playerModel)), 'the renderer loads the player model')
    .toBe(true);
  await expect(game(page)).toHaveAttribute('data-say', ARRIVAL[ARRIVAL.length - 1]!, { timeout: 40_000 });
  await expect(game(page)).toHaveAttribute('data-say', '', { timeout: 10_000 });
}

/** Continues a game saved in the coach station just after the Arrival and the cop naming The Three Crows: a new game, less the wait. */
export async function arrive(page: Page): Promise<void> {
  await seedSave(page, { room: content.coachStation, act: '1', stats: content.newStats, ...ARRIVED });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  await expect.poll(() => playerPosition(page)).not.toBeNull();
}

/**
 * From the coach station to outside The Three Crows, by the map: the way out opens it, once it has
 * the pub marked on it. The cat takes a free map, if he hasn't yet, and hands it to the cop, which
 * sets off the cop's trigger without the AI (dialogue spec, "Triggers without the AI"): he marks it.
 */
export async function toOutsidePub(page: Page): Promise<void> {
  // Fresh off the coach the cop's chat is open, a written one: asked where the musicians play, he
  // names The Three Crows (`crows-named`). Then the cat moves along.
  // Only while finding out where musicians play is open.
  if (await goal(page, goalNamed('ask-around')).count()) {
    await pickNext(page, 'cop-act1', 'crows-where');
    await expect(goal(page, goalNamed('reach-crows'))).toBeAttached({ timeout: 20_000 });
    await pickNext(page, 'cop-act1', null);
    await expect(conversation(page)).toBeHidden({ timeout: 20_000 });
    await skipLines(page);
  }
  if ((await hotspot(page, content.mapStand).count()) > 0) {
    await clickHotspot(page, content.mapStand);
    await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  }
  await useItemOn(page, content.mapItem, content.cop);
  await expect(game(page)).not.toHaveAttribute('data-say', '', { timeout: 10_000 });
  await clickHotspot(page, content.wayOut);
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 20_000 });
  await clickHotspot(page, content.places.pub);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening, { timeout: 20_000 });
}

/** Opens the map from the inventory, in any room of the street, once any lines up are over. */
export async function openMap(page: Page): Promise<void> {
  // A cutscene (an exchange of lines, such as a trigger's) holds the input until it is over.
  const cue = (await game(page).getAttribute('data-cue')) === 'on';
  const saying = ((await game(page).getAttribute('data-say')) ?? '') !== '';
  if (cue || saying || (await game(page).getAttribute('data-close-up'))) await skipLines(page);
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 30_000 });
  // Open already (a way out that leads to it): used again it would close.
  if ((await game(page).getAttribute('data-scene')) === content.map) return;
  await clickItem(page, content.mapItem);
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
}

/** Opens the map and goes to one of its marked places: the only way between the outdoor places. */
export async function travel(page: Page, place: RegExp, room: string): Promise<void> {
  await openMap(page);
  await clickHotspot(page, place);
  await expect(game(page)).toHaveAttribute('data-scene', room);
}

/** Starts just after the Arrival and walks up the road, to outside The Three Crows. */
export async function startOutsidePub(page: Page): Promise<void> {
  await arrive(page);
  await toOutsidePub(page);
}

export async function enterPub(page: Page): Promise<void> {
  await clickHotspot(page, content.pubDoor);
  // The door's leaf swings open first, and the 27 m pub (its crowd and props) loads behind it:
  // seconds on CI's software rendering.
  await expect(game(page)).toHaveAttribute('data-scene', content.pubInterior, { timeout: 20_000 });
}

/** Clicks the room at scene pixels, whatever size the canvas is scaled to. */
export async function clickScene(page: Page, at: { x: number; y: number }): Promise<void> {
  const canvas = page.locator('#game canvas');
  const box = await canvas.boundingBox();
  if (!box) throw new Error('no game canvas');
  const scale = box.width / 1280;
  // A mouse click at the spot, as clickHotspot does: a locator click first waits for the canvas
  // to hold still over animation frames, seconds on CI's software-rendered browser.
  await page.mouse.click(box.x + at.x * scale, box.y + at.y * scale);
}

/**
 * The centre of a hotspot's button, in page pixels. The button lies over the hotspot's model
 * but lets the pointer through to the canvas, so pointing there points at the model.
 */
async function hotspotCentre(page: Page, name: string | RegExp): Promise<{ x: number; y: number }> {
  // A room's buttons are placed over its models once they are drawn, a moment after it shows.
  await expect.poll(() => hotspot(page, name).boundingBox(), `hotspot ${name} is placed`).not.toBeNull();
  const box = await hotspot(page, name).boundingBox();
  if (!box) throw new Error(`no hotspot ${name}`);
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

/** Moves the pointer over the room where a hotspot is drawn. */
export async function pointAtHotspot(page: Page, name: string | RegExp): Promise<void> {
  const at = await hotspotCentre(page, name);
  await page.mouse.move(at.x, at.y);
}

/**
 * Finds a hotspot past the edge of a wide room's view (the crows sit at the pub's two ends) by
 * scrolling the view its way, then the other. One already in view is left where it is.
 */
export async function lookFor(page: Page, name: string | RegExp): Promise<void> {
  // A room's buttons and its edge arrows show once it is drawn, a moment after it is entered; a
  // button out of view is hidden, so with arrows up it is given a moment more before looking round.
  const arrows = page.getByRole('button', { name: /^More room to the/ });
  await expect(hotspot(page, name).or(arrows).first()).toBeVisible({ timeout: 30_000 });
  // The buttons move on the next drawn frame: just out of a close-up they still lie where it
  // had them, a far hotspot "visible" among them.
  await frames(page, 2);
  if (await hotspot(page, name).isVisible()) return;
  await page.waitForTimeout(1500);
  const left = await isLeftOfPlayer(page, name);
  for (const dir of left ? (['left', 'right'] as const) : (['right', 'left'] as const)) {
    if (await hotspot(page, name).isVisible()) return;
    await scrollToward(page, name, dir);
  }
  // The arrows walk the cat along: the view comes to rest once he does.
  await expect(game(page)).toHaveAttribute('data-player-animation', 'idle', { timeout: 30_000 });
}

/** Whether the room's content puts a hotspot to the left of the player; false for a room or hotspot it hasn't. */
async function isLeftOfPlayer(page: Page, name: string | RegExp): Promise<boolean> {
  const room = (await game(page).getAttribute('data-scene')) ?? '';
  const at = Number(((await game(page).getAttribute('data-player')) ?? '').split(',')[0]);
  let hotspots: { name: string; walkTo?: { x: number } }[] = [];
  try {
    hotspots = contentFile(`rooms/${room}.json`).hotspots;
  } catch {
    return false;
  }
  const wanted = hotspots.find((h) => (typeof name === 'string' ? h.name === name : name.test(h.name)));
  return !!wanted?.walkTo && wanted.walkTo.x < at;
}

/**
 * Lines in close-up move the room's hotspots, and a cutscene (a click's exchange among them)
 * ignores clicks: skips the lines, then waits for the cutscene to end and the camera to come back.
 * A line still up hides the room's buttons too.
 */
async function backToRoom(page: Page): Promise<void> {
  const cue = (await game(page).getAttribute('data-cue')) === 'on';
  const saying = ((await game(page).getAttribute('data-say')) ?? '') !== '';
  if (cue || saying || (await game(page).getAttribute('data-close-up'))) await skipLines(page);
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 30_000 });
}

/** Clicks the room where a hotspot is drawn. */
export async function clickHotspot(page: Page, name: string | RegExp): Promise<void> {
  await backToRoom(page);
  await lookFor(page, name);
  const at = await pointUntilHovered(page, name);
  await page.mouse.click(at.x, at.y);
}

/**
 * Talks to a character through its hotspot's button, as a keyboard player would: in the busy pub
 * the waitress serving the tables can be the one in front where the character is drawn, and a
 * click on the room then lands on her.
 */
export async function talkTo(page: Page, name: string | RegExp): Promise<void> {
  await backToRoom(page);
  await lookFor(page, name);
  await expect(hotspot(page, name)).toBeAttached({ timeout: 30_000 });
  await hotspot(page, name).dispatchEvent('click');
}

/**
 * Picks a reply of the chat that is open, a written one's too (docs/CONVERSATIONS.md): it is offered
 * once the lines before it have been said.
 */
export async function pick(page: Page, reply: RegExp): Promise<void> {
  await conversation(page).getByRole('button', { name: reply }).click({ timeout: 45_000 });
}

/** Waits until the page has drawn `count` more animation frames. */
async function frames(page: Page, count: number): Promise<void> {
  await page.evaluate(
    (n) =>
      new Promise<void>((done) => {
        let left = n;
        const next = () => (--left <= 0 ? done() : requestAnimationFrame(next));
        requestAnimationFrame(next);
      }),
    count,
  );
}

/**
 * Points at a hotspot until the game says it is the one under the pointer. A character on its
 * rounds stops under the pointer (scenes spec, "Characters walk their rounds"), so it is pointed
 * at again where it has got to; and one that has walked in front of the hotspot is left a moment
 * (pointer away) to walk on. Gives the point to click: under the pointer, and holding still there.
 *
 * Right after a close-up the view is still cutting back to the room (CUT_MS), so the hotspot
 * moves on screen though the game said it was under the pointer, and the game only says what is
 * under the pointer when it moves: a click there a moment later can land on the floor (the crows'
 * test). So it is pointed at until it stays put, where the game says it is.
 */
export async function pointUntilHovered(page: Page, name: string | RegExp): Promise<{ x: number; y: number }> {
  const wanted = typeof name === 'string' ? new RegExp(`^${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`, 'i') : name;
  for (let i = 0; i < 12; i++) {
    const at = await hotspotCentre(page, name);
    await page.mouse.move(at.x, at.y);
    await page.waitForTimeout(150);
    const hovered = (await game(page).getAttribute('data-hover')) ?? '';
    if (wanted.test(hovered)) {
      // Still where it was pointed at after a few frames drawn: the view and the character have
      // come to rest. Timed waits alone aren't enough on CI's software rendering, where a frame
      // can take longer than the wait: the view, still cutting back from a close-up, then moves
      // after the check, and the click lands on the character beside it (the crows' test).
      await frames(page, 3);
      const now = await hotspotCentre(page, name);
      if (Math.hypot(now.x - at.x, now.y - at.y) >= 2) continue;
      // And still the one under the pointer: someone walking their rounds (the pub's waitress)
      // can have stepped in front meanwhile. The game reads what is under the pointer as it moves.
      const still = { x: at.x + 1, y: at.y };
      await page.mouse.move(still.x, still.y);
      await frames(page, 2);
      if (wanted.test((await game(page).getAttribute('data-hover')) ?? '')) return still;
      continue;
    }
    // Missed (it walked on from under the pointer): point again where it is now.
    if (hovered === '') continue;
    // Another hotspot in front of it (a character on its rounds) is left a moment to walk on.
    // Away for longer than a character stays put once no longer pointed at (app/patrol.ts LINGER_MS).
    await page.mouse.move(1, 1);
    await page.waitForTimeout(2000);
  }
  return hotspotCentre(page, name);
}

/**
 * Skips the lines up with ".", while a line is up or a cutscene holds the input (a cutscene can
 * pause between lines), then waits for the close-up to ease back to the room.
 */
export async function skipLines(page: Page): Promise<void> {
  const busy = async () =>
    (await game(page).getAttribute('data-say')) !== '' || (await game(page).getAttribute('data-cue')) === 'on';
  // Up to 200 presses: the Song Master's lesson alone has dozens of lines.
  for (let i = 0; i < 200 && (await busy()); i++) {
    await page.keyboard.press('.');
    await page.waitForTimeout(100);
  }
  await expect(game(page)).toHaveAttribute('data-say', '');
  await page.waitForTimeout(1_500);
}

/** The colour the canvas shows at scene pixels, read from a 1 x 1 screenshot. */
export async function scenePixel(page: Page, at: { x: number; y: number }): Promise<number[]> {
  const box = await page.locator('#game canvas').boundingBox();
  if (!box) throw new Error('no game canvas');
  const scale = box.width / 1280;
  const clip = { x: box.x + at.x * scale, y: box.y + at.y * scale, width: 1, height: 1 };
  const png = await page.screenshot({ clip });
  return [...firstPixel(png)];
}

/** The colour of one pixel of the page, at a point in CSS pixels (where a view that follows the cat rests). */
export async function pagePixel(page: Page, at: { x: number; y: number }): Promise<number[]> {
  const png = await page.screenshot({ clip: { x: Math.round(at.x), y: Math.round(at.y), width: 1, height: 1 } });
  return [...firstPixel(png)];
}

// A one-pixel PNG has a single scanline, and every PNG filter leaves its first pixel as is.
function firstPixel(png: Buffer): Buffer {
  const idat: Buffer[] = [];
  for (let at = 8; at < png.length; ) {
    const length = png.readUInt32BE(at);
    if (png.toString('ascii', at + 4, at + 8) === 'IDAT') idat.push(png.subarray(at + 8, at + 8 + length));
    at += length + 12;
  }
  return inflateSync(Buffer.concat(idat)).subarray(1, 4);
}

export async function playerPosition(page: Page): Promise<{ x: number; y: number } | null> {
  const value = await game(page).getAttribute('data-player');
  if (!value) return null;
  const [x, y] = value.split(',').map(Number);
  const room = (await game(page).getAttribute('data-scene')) ?? '';
  return inMetres(room) ? scenePoint(room, { x: x!, z: y! }) : { x: x!, y: y! };
}

/** Whether Tune Story's room `room` writes its floor points in metres (#233); a room it hasn't is in scene pixels. */
function inMetres(room: string): boolean {
  try {
    return 'z' in contentFile(`rooms/${room}.json`).start;
  } catch {
    return false;
  }
}

/**
 * A floor point of one of Tune Story's rooms, as content writes it, in the scene pixels of the
 * room's cam_main, whole: as it is when written {x, y}, and when written {x, z} in metres (#233)
 * where cam_main draws it on the floor. So the tests' points and positions are in scene pixels
 * whichever way the content is written.
 */
export function scenePoint(room: string, at: { x: number; y: number } | { x: number; z: number }): { x: number; y: number } {
  if (!('z' in at)) return { x: at.x, y: at.y };
  const glb = sceneOf(room);
  const seen = glb ? seenAt(glb, [at.x, 0, at.z]) : null;
  if (!seen) throw new Error(`no scene to draw ${room}'s floor points with`);
  return { x: Math.round(seen.x), y: Math.round(seen.y) };
}

/**
 * Where the middle of a part of a room's scene is drawn from its camera, in scene pixels: the
 * middle of the bounds of the meshes under its node `name` (as Blender exports them, in the
 * scene's own space), such as a building on the map (`hit_pub`).
 */
export function sceneNodePoint(room: string, name: string): { x: number; y: number } {
  const glb = sceneOf(room);
  const node = glb?.nodes.find((n) => n.name === name);
  if (!glb || !node) throw new Error(`${room}'s scene has no node ${name}`);
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  const visit = (index: number) => {
    const n = glb.nodes[index]!;
    for (const primitive of n.mesh === null ? [] : glb.meshes[n.mesh]!) {
      for (let k = 0; k < 3; k++) {
        min[k] = Math.min(min[k]!, primitive.bounds!.min[k]!);
        max[k] = Math.max(max[k]!, primitive.bounds!.max[k]!);
      }
    }
    n.children.forEach(visit);
  };
  visit(glb.nodes.indexOf(node));
  const seen = seenAt(glb, [(min[0]! + max[0]!) / 2, (min[1]! + max[1]!) / 2, (min[2]! + max[2]!) / 2]);
  if (!seen) throw new Error(`can't see ${name} in ${room}`);
  return { x: Math.round(seen.x), y: Math.round(seen.y) };
}

/** Holds an inventory item, then clicks a hotspot with it. */
export async function useItemOn(page: Page, item: string | RegExp, target: string | RegExp): Promise<void> {
  // Walking over to a target out of view puts a held item down, so the walk comes first.
  await backToRoom(page);
  await lookFor(page, target);
  await holdItem(page, item);
  await clickHotspot(page, target);
}

/** Selects an inventory item, then clicks another inventory item with it. */
export async function useItemOnItem(page: Page, item: string | RegExp, other: string | RegExp): Promise<void> {
  await clickItem(page, item);
  await clickItem(page, other);
}

/** To the High Street, by the map. */
export async function toHighStreet(page: Page): Promise<void> {
  await travel(page, content.places.highStreet, content.highStreet);
}

/** To the music shop on the High Street, by the map. */
export async function toMusicShop(page: Page): Promise<void> {
  await toHighStreet(page);
  await clickHotspot(page, content.musicShop);
  await expect(game(page)).toHaveAttribute('data-scene', content.musicShopRoom);
}

/**
 * Scrolls a wide room's view toward `dir` by its edge arrow until a hotspot past that edge is
 * drawn in the view (its button shows), as a player looks along a street before walking there.
 */
export async function lookToward(page: Page, name: string | RegExp, dir: 'left' | 'right'): Promise<void> {
  await scrollToward(page, name, dir);
  await settled(page, name);
}

/** Presses the edge arrow toward `dir` until a hotspot is in view or there is no more room that way. */
async function scrollToward(page: Page, name: string | RegExp, dir: 'left' | 'right'): Promise<void> {
  const more = page.getByRole('button', { name: `More room to the ${dir}` });
  // By the clock, not by presses: the pub is 27 m from end to end, and the cat's walk along it takes
  // far longer on CI's software-rendered browser. Giving up halfway turns the search back the other way.
  const until = Date.now() + 60_000;
  while (Date.now() < until && !(await hotspot(page, name).isVisible())) {
    // Pressed as talkTo presses a button: a locator click waits for it to hold still over animation
    // frames, seconds on CI's software-rendered browser. The view can still be gliding from the last
    // press, and at the room's end the arrow goes as it is pressed.
    if (await more.isVisible()) await more.dispatchEvent('click', {}, { timeout: 1000 }).catch(() => undefined);
    await page.waitForTimeout(1500);
    if (!(await more.isVisible())) return;
  }
}

/** The view glides as it scrolls: waits until a hotspot is drawn in the same place twice running. */
async function settled(page: Page, name: string | RegExp): Promise<void> {
  let was = await hotspot(page, name).boundingBox();
  await expect
    .poll(async () => {
      const now = await hotspot(page, name).boundingBox();
      const still = !!was && !!now && Math.hypot(now.x - was.x, now.y - was.y) < 1;
      was = now;
      return still;
    }, { intervals: [500] })
    .toBe(true);
}

/** To the Co-op on the High Street, by the map: it is along to the right of the street's first view. */
export async function toCoOp(page: Page): Promise<void> {
  await toHighStreet(page);
  await toCoOpFromHere(page);
}

/** Into the Co-op from where the cat is on the High Street. */
async function toCoOpFromHere(page: Page): Promise<void> {
  await lookToward(page, content.coOp, 'right');
  // Through its button, as a keyboard player would: the shopfront is wide, and a click while the
  // view still drifts can land on the pavement in front of it.
  await talkTo(page, content.coOp);
  await expect(game(page)).toHaveAttribute('data-scene', content.coOpRoom, { timeout: 20_000 });
}

/**
 * To the Co-op's noticeboard, where the Song Master's flyer is pinned: the board is past the left
 * of the Co-op's first view, so the view is scrolled there before the cat walks up to it.
 */
export async function toNoticeboard(page: Page): Promise<void> {
  await toCoOp(page);
  await lookToward(page, content.noticeboard, 'left');
  await talkTo(page, content.noticeboard);
  await expect(game(page)).not.toHaveAttribute('data-say', '', { timeout: 20_000 });
  await skipLines(page);
}

/**
 * From the High Street to the Co-op's noticeboard for the Song Master's flyer, and back out to the
 * High Street with it: the cat comes out by the Co-op, along the street from the Song Master's door.
 */
export async function fetchFlyer(page: Page): Promise<void> {
  await toCoOpFromHere(page);
  await lookToward(page, content.lessonFlyer, 'left');
  await clickHotspot(page, content.lessonFlyer);
  await expect(inventoryItem(page, content.lessonFlyer)).toBeAttached();
  await skipLines(page);
  await lookToward(page, content.wayOut, 'right');
  await talkTo(page, content.wayOut);
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet, { timeout: 20_000 });
}

/**
 * Matches backend requests by path, whatever origin the build's apiBase() (src/services/api.ts)
 * resolves to: the production API, or another one when the build sets VITE_API_BASE.
 */
function apiPath(prefix: string): (url: URL) => boolean {
  return (url) => url.pathname.startsWith(prefix);
}

export type { DialogueTurn };

/**
 * Stands in for the backend's dialogue endpoint (#6): `turn` gets the request body
 * ({ game, character, reply, carrying }; game is null for Tune Story, reply is null when the
 * conversation starts, carrying the items the cat carries) and returns the response the game
 * should see.
 */
export async function stubDialogue(
  page: Page,
  turn: (body: {
    game: string | null;
    character: string;
    reply: string | null;
    carrying: string[];
    showing?: string;
    fired?: string;
  }) => DialogueTurn,
): Promise<void> {
  await page.route(apiPath('/dialogue/'), (route: Route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(turn(route.request().postDataJSON())),
    }),
  );
}

/**
 * Stands in for the backend's save storage (#10): whatever the game PUTs or POSTs to a path
 * is what a later GET of that path returns. Share one `store` between pages to survive a
 * closed browser tab.
 */
export async function stubSaves(page: Page, store: Map<string, string>): Promise<void> {
  await page.route(apiPath('/saves'), async (route: Route) => {
    const path = new URL(route.request().url()).pathname;
    if (route.request().method() === 'GET') {
      const saved = store.get(path);
      // No save is 204, not 404: the browser logs a 404 as a console error, which fails the test.
      if (saved) await route.fulfill({ status: 200, contentType: 'application/json', body: saved });
      else await route.fulfill({ status: 204, body: '' });
      return;
    }
    if (route.request().method() === 'DELETE') store.delete(path);
    else store.set(path, route.request().postData() ?? '');
    await route.fulfill({ status: 204, body: '' });
  });
}

/** A saved game, as the title screen's Continue loads it, with the fields the tests set; seedSave stamps the rest. */
export type Save = Required<Pick<SaveGame, 'room' | 'act' | 'goals' | 'stats'>> &
  Pick<SaveGame, 'flags' | 'inventory' | 'gameId' | 'addedGoals' | 'journey' | 'song' | 'fired' | 'at' | 'named' | 'known' | 'day'>;

let seeds = 0;

/** Every character of the built-in game: a seeded save has heard all their names unless it says otherwise. */
const EVERYONE: string[] = (() => {
  const characters = JSON.parse(readFileSync(new URL('../../src/content/characters.json', import.meta.url), 'utf8'));
  return (Array.isArray(characters) ? characters : characters.characters).map((c: { id: string }) => c.id);
})();

/**
 * Puts a saved game where Continue finds it: in this browser and behind the backend's saves.
 * Each call seeds once, on the next page load; whatever the game saves afterwards is what a
 * reload finds, until the next call.
 */
export async function seedSave(page: Page, save: Save): Promise<void> {
  // Strangers (schema 1.65) are called by a description until their name is heard; the tests that
  // seed a save find characters by name, so the built-in game's saves know everyone unless they say.
  const named = save.named ?? (save.gameId ? undefined : EVERYONE);
  const game = JSON.stringify({ version: 1, savedAt: new Date().toISOString(), ...save, ...(named && { named }) });
  // Init scripts rerun, in order, on every navigation. The tab's sessionStorage remembers
  // which seeds were already written, so a reload doesn't overwrite what the game saved.
  const seed = `punland.e2e.seed.${++seeds}`;
  await page.addInitScript(
    ([key, value, seed]) => {
      if (sessionStorage.getItem(seed) !== null) return;
      localStorage.setItem(key, value);
      sessionStorage.setItem(seed, 'written');
    },
    [SAVE_KEY, game, seed] as const,
  );
  let latest: string | null = game;
  await page.route(apiPath('/saves'), async (route: Route) => {
    const method = route.request().method();
    if (method === 'GET') {
      if (latest) await route.fulfill({ status: 200, contentType: 'application/json', body: latest });
      else await route.fulfill({ status: 204, body: '' });
      return;
    }
    latest = method === 'DELETE' ? null : (route.request().postData() ?? '');
    await route.fulfill({ status: 204, body: '' });
  });
}

export { SUPPORTED_SCHEMA };

/**
 * A game bundle as Annie exports it, served by serveBundle. Content and registry files sit at
 * the paths the content and asset validators already name them by (`content/rooms/<room>.json`,
 * `assets/models.json`) and character sheets at `characters/<id>.json`; `manifest.json` lists
 * those files, since a static host cannot list a folder. Models are not listed: they sit at their
 * registry `model3d.file`, a path on this site, as the Punland repository holds them
 * (interstellarai.net#322).
 */
export interface Bundle {
  manifest: Record<string, unknown>;
  /** Bundle-relative path -> its JSON: content, the registry and character sheets. */
  json: Record<string, unknown>;
  /** Registry glb path, on this site -> the file under frontend/public/ whose bytes it serves. */
  models: Record<string, string>;
}

/** A bundle's manifest: the game, its title, the schema version, its first world and its files. */
export function manifest(
  game: string,
  name: string,
  version: string,
  world: string,
  json: Record<string, unknown>,
  extra: Record<string, unknown> = {},
): Record<string, unknown> {
  return { game, name, schemaVersion: version, world, files: Object.keys(json).sort(), ...extra };
}

/** The page that plays a bundle served by serveBundle under that name. */
export const bundleUrl = (name: string): string => `/?bundle=/bundles/${name}/manifest.json`;

/**
 * Serves a bundle at /bundles/<name>/, same-origin, and its models at their paths on the site.
 * Returns the paths the game asked for, as it asks: bundle-relative, and a model's registry path.
 */
export async function serveBundle(page: Page, name: string, bundle: Bundle): Promise<string[]> {
  const served: string[] = [];
  const root = `/bundles/${name}/`;
  await page.route((url) => url.pathname.startsWith(root), async (route: Route) => {
    const path = new URL(route.request().url()).pathname.slice(root.length);
    served.push(path);
    if (path === 'manifest.json') await route.fulfill({ json: bundle.manifest });
    else if (Object.hasOwn(bundle.json, path)) await route.fulfill({ json: bundle.json[path] });
    else await route.fulfill({ status: 404, body: '' });
  });
  await page.route((url) => Object.hasOwn(bundle.models, url.pathname.slice(1)), async (route: Route) => {
    const path = new URL(route.request().url()).pathname.slice(1);
    served.push(path);
    await route.fulfill({ path: publicFile(bundle.models[path]!), contentType: 'model/gltf-binary' });
  });
  return served;
}

const publicFile = (file: string): string => fileURLToPath(new URL(`../../public/${file}`, import.meta.url));

function readJson(url: URL): unknown {
  return JSON.parse(readFileSync(url, 'utf8'));
}

/**
 * Tune Story as a bundle, built from the content in this repository. It stands in for Annie's
 * export of it until the content has moved to Annie.
 */
export function tuneStoryBundle(): Bundle {
  const json: Record<string, unknown> = {};
  const contentDir = new URL('../../src/content/', import.meta.url);
  for (const file of readdirSync(contentDir, { recursive: true, encoding: 'utf8' }).filter((f) => f.endsWith('.json')))
    json[`content/${file}`] = readJson(new URL(file, contentDir));
  // Read, not imported: Playwright's loader cannot import JSON, so registry.ts cannot load here.
  const registry = readJson(new URL('../../src/assets/models.json', import.meta.url)) as {
    models: Pick<Model, 'model3d'>[];
  };
  json['assets/models.json'] = registry;
  const sheets = new URL('../../../backend/src/punland_api/content/characters/', import.meta.url);
  for (const file of readdirSync(sheets).filter((f) => f.endsWith('.json')))
    json[`characters/${file}`] = readJson(new URL(file, sheets));
  const models = Object.fromEntries(registry.models.map(({ model3d }) => [model3d.file, model3d.file]));
  const worlds = json['content/worlds.json'] as { worlds: Pick<World, 'id'>[] };
  const version = `${SUPPORTED_SCHEMA.major}.${SUPPORTED_SCHEMA.minor}`;
  return { manifest: manifest('tune-story', 'Tune Story', version, worlds.worlds[0]!.id, json), json, models };
}

/**
 * A small second game, The Lighthouse: one world, one room on the jetty with a tide table to
 * look at and its keeper to talk to. Its room is laid out on the coach station's scene model, whose bytes it serves as
 * its own, so its floor and its hit_board node are real. `edit` changes its files before the
 * manifest lists them; `extra` adds fields to the manifest.
 */
export function lighthouse(edit?: (json: Json) => void, extra: Json = {}, version = `${SUPPORTED_SCHEMA.major}.${SUPPORTED_SCHEMA.minor}`): Bundle {
  const station = tuneStoryBundle().json['content/rooms/coach-station.json'] as Json;
  const board = station.hotspots.find((spot: Json) => spot.id === 'board');
  const cop = station.hotspots.find((spot: Json) => spot.id === 'cop');
  const json: Json = {
    'content/worlds.json': { worlds: [{ id: 'island', name: 'Island', start: 'jetty' }] },
    'content/items.json': { start: [], items: { lamp: { name: 'Lamp', noUse: 'Not the lamp.' } } },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [{ id: 'keeper', name: 'Keeper', model: 'character/keeper' }],
    },
    'content/objects.json': { objects: [] },
    'content/stats.json': { stats: [] },
    'content/acts.json': { acts: [{ id: 'one', name: 'Chapter One', goals: [{ id: 'light', name: 'Light the lamp' }] }] },
    'content/rooms/jetty.json': {
      model: 'scene/jetty',
      world: 'island',
      label: 'THE JETTY',
      place: { verb: 'On', name: 'the jetty' },
      hint: 'Look around.',
      start: station.start,
      walkable: station.walkable,
      hotspots: [
        { ...board, name: 'Tide table', interactions: [{ verb: 'look', effects: [{ say: 'High tide at nine.' }] }] },
        {
          id: 'keeper',
          name: 'Keeper',
          verb: 'Talk to',
          target: { entity: 'keeper', at: cop.target.at },
          walkTo: cop.walkTo,
          interactions: [{ verb: 'talk', effects: [{ talk: 'keeper' }] }],
        },
      ],
    },
    'characters/keeper.json': { name: 'Keeper', sheet: 'You keep the lighthouse.', canned: 'Mind the tide.' },
    'assets/models.json': {
      models: [
        { id: 'scene/jetty', kind: 'scene', model3d: { file: 'models/scenes/jetty.glb', placeholder: false } },
        {
          id: 'character/protagonist',
          kind: 'character',
          model3d: { file: 'models/characters/protagonist.glb', placeholder: false },
        },
        { id: 'character/keeper', kind: 'character', model3d: { file: 'models/characters/keeper.glb', placeholder: false } },
      ],
    },
  };
  edit?.(json);
  return {
    manifest: manifest('lighthouse', 'The Lighthouse', version, 'island', json, extra),
    json,
    models: {
      'models/scenes/jetty.glb': 'models/scenes/coach-station.glb',
      'models/characters/protagonist.glb': 'models/characters/protagonist.glb',
      'models/characters/keeper.glb': 'models/characters/cop.glb',
    },
  };
}

/** Where the game says why it will not play a bundle, or continue a save. */
export const bundleProblem = (page: Page): Locator => page.getByRole('alert');

export async function continueGame(page: Page): Promise<void> {
  await page.goto('/');
  await page.getByRole('button', { name: 'Continue' }).click();
  // The 27 m pub, its crowd and props, takes seconds to load on CI's software rendering.
  await expect(game(page)).toHaveAttribute('data-scene', /\S/, { timeout: 20_000 });
}

/** The page Annie opens: the draft's files (manifest, content, registry) and its start, in the fragment. */
export function draftUrl(start: Json, edit?: (files: Json) => void): string {
  const bundle = tuneStoryBundle();
  const files: Json = { 'manifest.json': bundle.manifest };
  for (const [path, json] of Object.entries(bundle.json))
    if (!path.startsWith('characters/')) files[path] = structuredClone(json);
  edit?.(files);
  const packed = deflateRawSync(Buffer.from(JSON.stringify({ files, start }))).toString('base64url');
  return `/#draft=${packed}`;
}
