// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { startState } from '../../../src/app/draft';
import { loadContent } from '../../../src/content';
import {
  type Command,
  type Condition,
  type GameEvent,
  type GameState,
  type GoalId,
  type ItemId,
  type KnowledgeId,
  newGame,
} from '../../../src/domain';
import { allHold, apply, meeting } from '../../../src/rules';
import { type Step, chooseNext, commandOf } from '../support/chat';
import { ACT1_REPLIES } from './act1Replies';
import { goalIn, having, linesOf } from './files';

// Act 1's climax and dream sequences: camera zooms on the Holding Pen stage and bathroom mirror,
// every order of the crows' three yeses leading into Act 2, the single "all three crows agree"
// moment however the last yes lands, and the Song Master's lesson in the dream.

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const use = (item: string, hotspot: string): Command[] => [{ type: 'select', item }, activate(hotspot)];
const pick = (...targets: readonly (string | null)[]): Step => chooseNext(content, ...targets);
/** Picks each reply of one of Act 1's written chats in turn. */
const replies = (chat: keyof typeof ACT1_REPLIES): Step[] => ACT1_REPLIES[chat].map((next) => pick(next));
const item = (id: string) => id as ItemId;
const goal = (id: string) => id as GoalId;
const known = (id: string) => id as KnowledgeId;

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
  }
  return { state, events };
}

/**
 * State in The Three Crows with all three prerequisites met (mended guitar, Song Master's song,
 * Mayor's seal of approval) and ready for the crows' three yeses.
 */
function ready(): GameState {
  const at = startState(content, { act: '1', room: 'pub' });
  if ('problem' in at) throw new Error(at.problem);
  const when: Condition[] = [
    { has: item('guitar') },
    { not: { has: item('broken-guitar') } },
    { has: item('master-song') },
    { has: item('mayors-approval') },
    { has: item('map') },
    { flag: 'arrived' },
    { flag: 'crows-marked' },
    { flag: 'crows-explained' },
    { flag: 'talked-sheryl-caw' },
    { flag: 'talked-second-crow' },
    { flag: 'talked-third-crow' },
    { goal: goal('arrival') },
    { goal: goal('go-crows') },
    { goal: goal('meet-crows') },
    { goal: goal('fix-guitar') },
    // Required so `play-crows` completes when the third crow agrees.
    { goal: goal('bring-cheese') },
    { goal: goal('get-approval') },
    { goal: goal('get-job') },
    { goal: goal('get-address') },
    { shown: goal('working-guitar') },
    { shown: goal('own-song') },
    { shown: goal('lives-here') },
    { known: known('mem-coach') },
    { known: known('mem-map') },
    { known: known('mem-crows') },
    { flag: 'mane-given' },
    { flag: 'song-lesson' },
    { flag: 'lesson-dreamed' },
  ];
  const state = meeting(content, at.state, when);
  expect(when.filter((c) => !allHold(content, state, [c]))).toEqual([]);
  return state;
}

describe('the first show and the three crows', () => {
  const start = ready();

  it('Edgar and Russell still state their conditions after the broken guitar is left at the shop', () => {
    const at = startState(content, { act: '1', room: 'pub' });
    if ('problem' in at) throw new Error(at.problem);
    const when: Condition[] = [
      { not: { has: item('broken-guitar') } },
      { has: item('repair-ticket') },
      { flag: 'guitar-at-shop' },
      { flag: 'crows-explained' },
      { goal: goal('meet-crows') },
    ];
    const droppedOff = meeting(content, at.state, when);
    expect(when.filter((c) => !allHold(content, droppedOff, [c]))).toEqual([]);
    expect(droppedOff.addedGoals).not.toContain('own-song');
    expect(droppedOff.addedGoals).not.toContain('lives-here');

    const afterEdgar = play(droppedOff, [activate('second-crow'), ...replies('askEdgar'), pick(null)]).state;
    expect(afterEdgar.addedGoals).toContain('own-song');

    const afterRussell = play(afterEdgar, [activate('third-crow'), ...replies('askRussell'), pick(null)]).state;
    expect(afterRussell.addedGoals).toContain('lives-here');
  });

  const yes: Record<string, Command[]> = {
    sheryl: use('guitar', 'sheryl-caw'),
    edgar: use('master-song', 'second-crow'),
    russell: use('mayors-approval', 'third-crow'),
  };
  const orders = [
    ['sheryl', 'edgar', 'russell'],
    ['sheryl', 'russell', 'edgar'],
    ['edgar', 'sheryl', 'russell'],
    ['edgar', 'russell', 'sheryl'],
    ['russell', 'sheryl', 'edgar'],
    ['russell', 'edgar', 'sheryl'],
  ];

  // Scenes spec, "Zooming in": the stage camera zooms on whoever sings, the dog and then the cat.
  it("zooms in on each song on the Holding Pen stage, the dog's and the cat's, and back out", () => {
    const zooms = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'zoomed' ? [e.hotspot] : []));
    const dog = play(start, ['sheryl', 'edgar', 'russell'].flatMap((crow) => yes[crow]!));
    expect(zooms(dog.events)).toEqual(['rival', 'player', null, 'mirror', null]);
    const dolly = dog.events.findIndex((e) => e.type === 'zoomed' && e.dolly !== undefined);
    const realisation = dog.events
      .slice(dolly)
      .filter((e) => e.type === 'zoomed' || e.type === 'expressed' || (e.type === 'said' && e.by === 'player'));
    // It is the Song Master's song, and singing it now would look like copying: his two lines as it sinks in.
    const dogSings = having(content.rooms['holding-pen']!.onStart, { set: 'dog-sang-first' }).effects;
    const realised = linesOf(
      dogSings.slice(dogSings.findIndex((e) => 'expression' in e && e.expression === 'surprised')),
    ).slice(0, 2);
    expect(realised).toHaveLength(2);
    expect(realisation.slice(0, 4)).toEqual([
      { type: 'zoomed', hotspot: 'player', dolly: 3000 },
      { type: 'expressed', who: 'player', expression: 'surprised' },
      ...realised.map((line) => expect.objectContaining({ type: 'said', line })),
    ]);
    expect(dog.events).toContainEqual({ type: 'expressed', who: 'player', expression: 'neutral' });
    // Scenes spec, "In the mirror".
    const bathroom = dog.events.slice(dog.events.findIndex((e) => e.type === 'roomChanged' && e.room === 'bathroom'));
    const mirror = bathroom.findIndex((e) => e.type === 'zoomed' && e.hotspot === 'mirror');
    expect(mirror).toBeGreaterThan(0);
    // What he says to the glass while it is close up, and what he can do about it once it is not.
    const dreamOpens = having(content.rooms.bathroom!.onStart, { set: 'dream-open' }).effects;
    const seen = linesOf(
      dreamOpens.slice(
        dreamOpens.findIndex((e) => 'zoom' in e),
        dreamOpens.findIndex((e) => 'zoomOut' in e),
      ),
    );
    const after = linesOf(dreamOpens.slice(dreamOpens.findIndex((e) => 'zoomOut' in e)));
    const lines = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    const out = bathroom.findIndex((e) => e.type === 'zoomed' && e.hotspot === null);
    expect(out).toBeGreaterThan(mirror);
    expect(lines(bathroom.slice(mirror, out))).toEqual(seen);
    expect(lines(bathroom.slice(out))).toEqual(after);
    expect(dog.state.room).toBe('bathroom');
    expect(dog.state.at.y).toBeLessThan(-1.8);
    expect(dog.state.flags['dream-open']).toBe(true);
    let state = play(dog.state, [{ type: 'enterWorld', world: 'dream' }, activate('songbook')]).state;
    const picks = (state.composing?.candidates ?? []).slice(0, 3).map((memory): Command => ({ type: 'songPick', memory }));
    state = play(state, [...picks, { type: 'songComposed', lines: null }]).state;
    expect(state.room).toBe('holding-pen');
    const cat = play(state, use('own-song', 'stage'));
    // His song on stage.
    expect(zooms(cat.events)).toEqual(['player', null]);
    // Up from the basement to the pub, closed for the night.
    expect(cat.events.flatMap((e) => (e.type === 'roomChanged' ? [e.room] : []))).toEqual(['pub']);
    expect(cat.state.flags['pub-closed']).toBe(true);
  });

  for (const order of orders) {
    it(`plays the first show and starts Act 2: ${order.join(', then ')}`, () => {
      let state = play(start, order.flatMap((crow) => yes[crow]!)).state;
      expect(state.goals).toEqual(expect.arrayContaining(['working-guitar', 'own-song', 'lives-here']));
      // The last yes leads down to the Holding Pen, where the dog sings first and the cat runs to the bathroom.
      expect(state.room).toBe('bathroom');
      // In the dream he writes in the songbook as in every act: three memories make a song, and
      // without the AI the game composes it from their lines (worlds spec, "A song from the dream").
      state = play(state, [{ type: 'enterWorld', world: 'dream' }, activate('songbook')]).state;
      expect(state.composing).toMatchObject({ need: 3, memories: true });
      const candidates = state.composing?.candidates ?? [];
      expect(candidates.length).toBeGreaterThanOrEqual(3);
      const picks = candidates.slice(0, 3);
      state = play(state, [
        ...picks.map((memory): Command => ({ type: 'songPick', memory })),
        { type: 'songComposed', lines: null },
      ]).state;
      expect(state.song?.memories).toEqual(picks);
      // Eyes open: he wakes back in the street, by the Holding Pen's stage.
      expect(state.room).toBe('holding-pen');
      expect(state.inventory.carried).toContain('own-song');
      // On the stage he sings the song he dreamed.
      const show = play(state, use('own-song', 'stage'));
      const said = show.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
      expect(said).toContain(`"${state.song!.lines[0]} / ${state.song!.lines[1]}"`);
      expect(show.events).toContainEqual(expect.objectContaining({ type: 'goalReached', goal: 'first-show' }));
      expect(show.state.act).toBe('2');
      expect(show.state.room).toBe('pub');
    });
  }

  // Progress spec, "The first show": "All three crows agree" is one moment, whichever crow says
  // the last yes and however it is said.
  describe('all three crows agree, however the last yes lands', () => {
    const AGREE = linesOf(goalIn(content, 'play-crows').onReach)[0];
    const lastYes: Record<string, { first: string[]; last: Step[] }> = {
      'Sheryl Caw, shown the guitar': { first: ['edgar', 'russell'], last: yes.sheryl! },
      'Edgar Allan Caw, given the song': { first: ['sheryl', 'russell'], last: yes.edgar! },
      'Russell Caw, shown the approval': { first: ['sheryl', 'edgar'], last: yes.russell! },
      'Sheryl Caw, in a conversation': { first: ['edgar', 'russell'], last: [activate('sheryl-caw'), pick('ret-guitar-1')] },
      'Edgar Allan Caw, in a conversation': { first: ['sheryl', 'russell'], last: [activate('second-crow'), pick('ret-song-1'), pick('ret-song-2'), pick('ret-song-3')] },
      'Russell Caw, in a conversation': { first: ['sheryl', 'edgar'], last: [activate('third-crow'), pick('ret-seal-1'), pick('ret-seal-2'), pick('ret-seal-3')] },
    };
    for (const [how, { first, last }] of Object.entries(lastYes)) {
      it(`by ${how}`, () => {
        const before = play(start, first.flatMap((crow) => yes[crow]!)).state;
        expect(before.goals).not.toContain('play-crows');
        const { state, events } = play(before, last);
        const said = events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
        expect(said.filter((line) => line === AGREE)).toHaveLength(1);
        expect(events).toContainEqual({ type: 'goalAdded', goal: 'first-show' });
        expect(state.goals).toContain('play-crows');
        const rooms = events.flatMap((e) => (e.type === 'roomChanged' ? [e.room] : []));
        expect(rooms.slice(0, 2)).toEqual(['holding-pen', 'bathroom']);
        const agreed = events.findIndex((e) => e.type === 'said' && e.line === AGREE);
        expect(agreed).toBeLessThan(events.findIndex((e) => e.type === 'roomChanged'));
        expect(state.talking).toBeUndefined();
        // The crow's chat ends upstairs: it doesn't follow him down.
        expect(state.chat).toBeUndefined();
        expect(state.choosing).toBeUndefined();
        expect(events.slice(events.findIndex((e) => e.type === 'roomChanged'))).not.toContainEqual(
          expect.objectContaining({ type: 'chatStarted' }),
        );
      });
    }
  });
});

describe("the Song Master's song in the dream", () => {
  /** The cat's lines as the Song Master's lesson dreams, carrying `guitar` (the broken one, or mended). */
  function lesson(guitar: 'broken-guitar' | 'guitar'): string[] {
    const begun = newGame(content);
    const dreaming: GameState = {
      ...begun,
      room: 'dream',
      flags: { ...begun.flags, 'lesson-dreaming': true },
      inventory: { ...begun.inventory, carried: [guitar] },
    };
    // The lesson's dream ends back in the flat, and the flat's own cutscene sees him out.
    const { state, events } = play(dreaming, [{ type: 'begin' }]);
    expect(state.flags['lesson-dreamed']).toBe(true);
    return events.flatMap((e) => (e.type === 'said' && e.by === 'player' ? [e.line] : []));
  }

  /** The cat's own lines in the lesson's dream as written for one guitar, and for the other. */
  const his = (guitar: object) =>
    linesOf(
      having(content.rooms.dream!.onStart, { flag: 'lesson-dreaming' }, guitar).effects.filter(
        (e) => 'say' in e && e.by === undefined,
      ),
    );
  const [broken, mended] = [his({ not: { has: 'guitar' } }), his({ has: 'guitar' })];

  it('is about the cat while his guitar is broken', () => {
    expect(lesson('broken-guitar')).toEqual(expect.arrayContaining(broken));
  });

  it('was about the cat once the shop has mended his guitar (the guitar first, then the lesson)', () => {
    const lines = lesson('guitar');
    expect(lines).toEqual(expect.arrayContaining(mended));
    expect(broken.filter((line) => lines.includes(line))).toEqual([]);
  });
});
