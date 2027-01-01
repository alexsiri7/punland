// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, gameFacts, newGame, settled } from '../../../src/domain';
import { allHold, apply } from '../../../src/rules';
import { type Step, chooseNext, commandOf, throughSingles } from '../support/chat';
import { ACT1_REPLIES } from './act1Replies';

// Dialogue spec, "What is settled stays settled": the game tells the backend which of the
// characters' triggers are spent (fired, their goals reached another way, or their act over) and
// which are still pending, so a character never asks again for what the cat has already done.
// Every state below is from the real content, played without the AI.

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
/** Everything on Gordon's recipe card into the mixing bowl. */
const BOWL_UP: Command[] = ['egg', 'herbs', 'butter', 'glass-of-milk'].map((item) => ({ type: 'combine', item, on: 'mixing-bowl' }));
const use = (item: string, hotspot: string): Command[] => [{ type: 'select', item }, activate(hotspot)];
/** Picks a reply of the written conversation going on by its target node id (null leaves). */
const pick = (...targets: readonly (string | null)[]): Step => chooseNext(content, ...targets);
/** Picks each reply of one of Act 1's written chats in turn. */
const replies = (chat: keyof typeof ACT1_REPLIES): Step[] => ACT1_REPLIES[chat].map((next) => pick(next));
/** Lionel talked down from his fifty-Pund flat to the room on Gutter Lane, the monitoring box ticked. */
const HAGGLE: Step[] = [
  pick('piano-flat'),
  pick('gutter-lane-room'),
  pick('monitoring-discount'),
  pick('stares-at-paws'),
  pick('read-a-tenant-pays', 'puts-it-on-tab'),
];
const leave: Command = { type: 'leave' };
/** The Holding Pen's amps wired as the shop's manual says. */
const AMP_LEADS: Command[] = [
  ['lead-bass', 'socket-1'],
  ['lead-treble', 'socket-4'],
  ['lead-mic', 'socket-3'],
  ['lead-mains', 'socket-2'],
].map(([a, b]) => ({ type: 'tieString', a: a!, b: b! }));
/** The bathroom chore: the mess flushed down the last stall (which breaks it), the floor mopped, the stall shut. */
const CLEAN_BATHROOM: Command[] = [
  activate('mess-chips'),
  activate('mess-glass'),
  activate('mess-pint'),
  activate('mess-cloth'),
  activate('last-stall'),
  ...use('bathroom-mess', 'last-stall-open'),
  activate('mop'),
  activate('last-stall-open'),
];
const useMap: Command = { type: 'useItem', item: 'map' };
const travel = (place: string): Command[] => [useMap, activate(place)];

/** Every state the game passes through, after each command and tick. */
const seen: GameState[] = [];

/** Applies each command, ticking after each until the player stands still and no wait is left. */
function play(state: GameState, commands: readonly Step[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, commandOf(command, state));
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
    seen.push(state);
  }
  return { state, events };
}

const offerTrigger = (character: string, id: string): Command => ({ type: 'offer', character, trigger: id });

/**
 * Up to Russell's three conditions met, the guitar mended and the Song Master's song carried: ready
 * for the three yeses (with the AI's one answer as a trigger).
 */
function ready(): GameState {
  const begun = play(newGame(content), [{ type: 'begin' }, pick(null)]).state;
  let { state } = play(begun, [
    activate('map-stand'),
    // The map handed to the cop: he marks it.
    ...use('map', 'cop'),
    ...replies('mapMarked'),
    activate('road'),
    activate('pub'),
    activate('door'),
  ]);
  expect(state.room).toBe('pub');

  // The crows: Sheryl explains the rules, and all three say what they want for their yes.
  state = play(state, [activate('sheryl-caw'), ...replies('crowsRules'), ...replies('crowsNeeds'), pick(null)]).state;
  expect(state.addedGoals).toEqual(expect.arrayContaining(['fix-guitar', 'own-song', 'lives-here', 'get-approval']));

  // The bartender's answer: the music shop. Nobody names the Mayor.
  state = play(state, [activate('bartender'), offerTrigger('bartender', 'answer-shop-strings')]).state;
  expect(state.flags['mayor-lead']).toBeUndefined();

  // Bob Marrow won't have the cat busk without a permit, and marks City Hall on his map. The permit
  // is on its counter, and the Mayor's office through its grand door: she explains you need a flat key
  // (opening get-address), and Paws plucks a golden hair straight from her hairbrush.
  // Then Lionel in the Co-op explains he only rents to folk with a job (opening get-job).
  state = play(state, [activate('door'), ...travel('high-street'), activate('bob-marrow'), ...replies('buskPermit'), pick(null)]).state;
  expect(state.flags['mayor-lead']).toBe(true);
  state = play(state, [
    ...travel('mayors-office'),
    activate('permits-counter'),
    activate('mayors-door'),
    activate('mayor'),
    ...replies('mayorNeedsKey'),
    pick(null),
    activate('hairbrush'),
    // Her door leads to City Hall, whose own opens the map.
    activate('door'),
    activate('door'),
    activate('high-street'),
    activate('co-op-door'),
    activate('landlord'),
    pick('lovely-places'),
    pick('if-hired'),
    pick(null),
    ...travel('pub'),
    activate('door'),
    activate('bartender'),
    offerTrigger('bartender', 'answer-trial-job'),
  ]).state;
  expect(state.inventory.carried).toEqual(expect.arrayContaining(['mane-string', 'busking-permit']));
  expect(state.flags['mane-plucked']).toBe(true);

  // The kitchen: Gordon's brief (and 20 for the ingredients) and the pantry's butter (the cheese is
  // chained up). The sink gives a dirty plate from the first click, before Gordon asks for one.
  state = play(state, [activate('kitchen'), activate('gordon-ram-sey'), pick('job-can-you-cook')]).state;
  state = throughSingles(content, state, (from, step) => play(from, [step]).state);
  state = play(state, [pick('where-to-get-ingredients'), activate('pantry-closed'), activate('butter-dish'), activate('cheese-bell'), activate('sink'), activate('door')]).state;
  expect(state.inventory.carried).toEqual(expect.arrayContaining(['butter', 'ingredient-money']));
  expect(state.inventory.carried).not.toContain('cheese');
  expect(state.inventory.carried).toContain('dirty-plate');
  // The bartender pours the milk.
  state = play(state, [activate('bartender'), offerTrigger('bartender', 'serve-milk'), leave]).state;

  // The Holding Pen, and out by its steps to the street.
  state = play(state, [activate('stairs'), activate('amps'), { type: 'closeStrings' }, activate('bathroom-door'), ...CLEAN_BATHROOM, activate('door'), activate('stairs')]).state;
  expect(state.room).toBe('opening');

  // The High Street by the map: the shop's last string gone, and the Song Master's flyer.
  state = play(state, [...travel('high-street'), activate('shop'), activate('shop-owner'), pick(null), activate('amp-manual'), activate('door'), activate('co-op-door'), activate('lesson-flyer'), activate('door')]).state;
  expect(state.flags['string-sold-out']).toBe(true);

  // The shop strings the guitar with the hair and mends it for Gordon's 20, and busking by Bob earns the herbs.
  state = play(state, [activate('shop'), activate('shop-owner'), ...replies('stringGuitar'), ...replies('payChef'), activate('door'), activate('busking-pitch')]).state;
  expect(state.inventory.carried).toEqual(expect.arrayContaining(['guitar', 'herbs']));
  expect(state.inventory.carried).not.toContain('broken-guitar');
  expect(state.addedGoals).toContain('working-guitar');

  // An egg from a Co-op hen: take the spray can Baa-nksy hands over in the alley, graffiti the outside NO FOXES sign into NO LOXES, then invite the fox inside to startle her out of her hiccups.
  state = play(state, [
    activate('alley'),
    activate('door'),
    ...use('spray-can', 'no-foxes-outside-clean'),
    activate('passer-fox'),
    { type: 'trigger', character: 'pub-regular-fox', trigger: 'follow-to-coop' },
    { type: 'leave' },
    activate('co-op-door'),
    activate('laid-egg'),
    activate('door'),
  ]).state;
  expect(state.inventory.carried).toContain('egg');
  state = play(state, [...travel('pub'), activate('door'), activate('kitchen'), activate('mixing-bowl'), ...BOWL_UP, ...use('mixing-bowl', 'stove')]).state;
  expect(state.inventory.carried).toContain('omelette-pan');
  // Straight from the pan won't do for Gordon: the dirty plate from the sink, which the goat at the bar licks clean.
  state = play(state, [...use('omelette-pan', 'gordon-ram-sey'), activate('door'), ...use('dirty-plate', 'regular-goat'), leave]).state;
  expect(state.flags['plate-cleaned']).toBe(true);
  state = play(state, [{ type: 'combine', item: 'omelette-pan', on: 'clean-plate' }, activate('kitchen')]).state;
  expect(state.inventory.carried).toContain('herb-omelette');
  // The omelette gives Gordon the munchies: he unchains the cheese, and a slice goes missing.
  state = play(state, [...use('herb-omelette', 'gordon-ram-sey'), activate('cheese-bell')]).state;
  expect(state.inventory.carried).toContain('cheese');
  // Down to the Holding Pen: the amps wired by the shop's manual.
  state = play(state, [activate('door'), activate('stairs'), activate('amps'), ...AMP_LEADS, { type: 'closeStrings' }]).state;
  expect(state.goals).toContain('connect-amps');
  const before = state.stats.money ?? 0;
  const hiring = play(state, [activate('stairs'), activate('door'), activate('bartender'), offerTrigger('bartender', 'answer-job-hired')]);
  state = hiring.state;
  expect(state.goals).toContain('hired');
  // She pays him for the trial there and then, once.
  expect(state.stats.money).toBe(before + 15);
  expect(JSON.stringify(hiring.events)).toContain('Fifteen Punds for tonight');

  // The landlord in the Co-op rents him a room on Gutter Lane, now he has a job.
  state = play(state, [activate('door'), ...travel('high-street'), activate('co-op-door'), activate('landlord'), pick('luxury-flat'), ...HAGGLE, activate('door')]).state;
  expect(state.inventory.carried).toContain('gutter-lane-key');
  expect(state.flags['room-rented']).toBe(true);

  // Back to the Mayor's office: showing her the flat key earns her official seal of approval.
  state = play(state, [...travel('mayors-office'), activate('mayors-door'), activate('mayor'), ...replies('mayorSeal'), activate('door'), activate('door')]).state;
  expect(state.inventory.carried).toContain('mayors-approval');
  expect(state.goals).toContain('get-approval');

  // The Song Master's lesson, which the intercom lets in only with the cheese.
  state = play(state, [activate('high-street'), ...use('cheese', 'intercom'), activate('flat-door')]).state;
  expect(state.room).toBe('high-street');
  expect(state.inventory.carried).toContain('master-song');

  state = play(state, [...travel('pub'), activate('door')]).state;
  expect(state.room).toBe('pub');
  return state;
}
const key = (character: string, trigger: string) => `${character}/${trigger}`;

/** Through the three yeses and the first show, to the start of Act 2. */
function wholeGame(): Record<string, GameState> {
  const at: Record<string, GameState> = {};
  let state = ready();
  at.before = state;
  state = play(state, use('guitar', 'sheryl-caw')).state;
  at.sheryl = state;
  state = play(state, use('master-song', 'second-crow')).state;
  at.edgar = state;
  state = play(state, use('mayors-approval', 'third-crow')).state;
  at.russell = state;
  state = play(state, [{ type: 'enterWorld', world: 'dream' }]).state;
  const picks = (state.composing?.candidates ?? []).slice(0, 4).map((id) => activate(`memory:${id}`));
  state = play(state, [...picks, { type: 'songComposed', lines: null }, { type: 'enterWorld', world: 'street' }]).state;
  state = play(state, [activate('door'), ...use('own-song', 'stage')]).state;
  at.act2 = state;
  return at;
}

const game = wholeGame();

describe("a character's spent triggers", () => {
  it('spends Sheryl Caw\'s yes when the guitar used on her reaches its goal, though her trigger never fired', () => {
    const before = settled(content, game.before!);
    expect(before.pending).toContain(key('sheryl-caw', 'saw-working-guitar'));
    expect(before.spent).not.toContain(key('sheryl-caw', 'saw-working-guitar'));

    const after = settled(content, game.sheryl!);
    expect(game.sheryl!.fired).not.toContain(key('sheryl-caw', 'saw-working-guitar'));
    expect(after.spent).toContain(key('sheryl-caw', 'saw-working-guitar'));
    expect(after.pending.filter((k) => k.startsWith('sheryl-caw/'))).toEqual([]);
  });

  it('keeps them spent in later acts, whose goals start empty', () => {
    expect(game.act2!.act).toBe('2');
    expect(game.act2!.goals).toEqual([]);
    const { spent, pending } = settled(content, game.act2!);
    for (const trigger of ['sheryl-caw/saw-working-guitar', 'second-crow/heard-own-song', 'third-crow/saw-approval']) {
      expect(spent).toContain(trigger);
    }
    expect(pending).toEqual(expect.arrayContaining(['bartender/booked-prime-slot']));
    // Nothing of Act 1's is left pending.
    const act1 = ['sheryl-caw', 'second-crow', 'third-crow', 'mayor', 'shop-owner', 'landlord'];
    expect(pending.filter((k) => act1.includes(k.split('/')[0]!))).toEqual([]);
  });

  it('goes to the backend with every turn', () => {
    const facts = gameFacts(content, game.act2!);
    expect(facts.spent).toEqual(settled(content, game.act2!).spent);
    expect(facts.pending).toEqual(settled(content, game.act2!).pending);
  });
});

/**
 * Whether none of a character's triggers is left for the cat: each spent, or neither able to fire
 * now, nor reaching a goal still to reach, nor held back by a `notYet` (the backend's objective_done).
 */
function objectiveDone(character: string, state: GameState): boolean {
  const triggers = content.characters[character]?.triggers ?? [];
  const { spent, pending } = settled(content, state);
  return (
    triggers.length > 0 &&
    triggers.every((t) => {
      const k = key(character, t.id);
      return spent.includes(k) || (!pending.includes(k) && !allHold(content, state, t.when) && !(t.notYet ?? []).some((n) => allHold(content, state, n.when)));
    })
  );
}

// The lint: an improvised character whose triggers can all be spent needs a brief for after them,
// and none of the briefs it had while it still wanted something from the cat may hold then.
describe('improvised characters after their objective', () => {
  const improv = Object.entries(content.characters).filter(([, c]) => (c.triggers ?? []).length > 0);
  const briefsAt = (character: string, state: GameState) =>
    (content.characters[character]!.briefs ?? []).filter((b) => (b.when ?? []).length > 0 && allHold(content, state, b.when));

  // Content gap to fix in Annie: the grumpy goat's Act 1 brief (he eats anything put in front of
  // him) still holds once he has licked the plate clean; he needs one for after it.
  const gaps = new Set(['pub-regular-goat']);
  for (const [id] of improv) {
    (gaps.has(id) ? it.fails : it)(`${id} has a brief for every state after its objective, and none of its asks`, () => {
      const asking = new Set(seen.filter((s) => !objectiveDone(id, s)).flatMap((s) => briefsAt(id, s)));
      // After it: a character whose part in the story hasn't come up yet isn't done with it.
      const begun = seen.findIndex((s) => !objectiveDone(id, s));
      const done = seen.filter((s, i) => i > begun && objectiveDone(id, s));
      for (const state of done) {
        const briefs = briefsAt(id, state);
        expect(briefs.length, `${id} has no brief in act ${state.act}, room ${state.room}`).toBeGreaterThan(0);
        for (const brief of briefs) expect(asking.has(brief), `${id} still asks in act ${state.act}: ${brief.text}`).toBe(false);
      }
    });
  }

  it('reaches each crow\'s objective, and Sheryl Caw\'s from her yes', () => {
    expect(objectiveDone('sheryl-caw', game.before!)).toBe(false);
    expect(objectiveDone('sheryl-caw', game.sheryl!)).toBe(true);
    for (const crow of ['sheryl-caw', 'second-crow', 'third-crow']) {
      expect(objectiveDone(crow, game.act2!)).toBe(true);
    }
  });
});
