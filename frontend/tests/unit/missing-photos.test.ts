import { afterEach, describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameState, holds, newGame } from '../../src/domain';
import { createStringsView } from '../../src/presentation/ui/strings';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { files } from './fixtures/content';

// Putting the case on the board shows what's missing (schema 1.95, Alex 2026-12-16): a deduction
// board's pin with `when` is up only while its conditions hold as the board opens. Otherwise it is
// an empty slot with its `missing` question pencilled in, no string runs to it, its `hunt` goal is
// added, and no story is told until every photo is up.

const PHOTOS = [
  { id: 'carton', name: 'A carton of Beet It!', picture: 'pictures/detectives-office/beet-it.webp' },
  { id: 'stain', name: 'The red on the floor', picture: 'pictures/detectives-office/paw-print.webp' },
  { id: 'song', name: "Bark's cheese song", picture: 'pictures/detectives-office/cheese-song.webp' },
  {
    id: 'cheese',
    name: "Bark's fridge",
    picture: 'pictures/detectives-office/fridge.webp',
    when: [{ flag: 'fridge-seen' }],
    missing: 'What does Bark keep at home?',
    hunt: 'search-flat',
  },
];
const BOARD = {
  connect: PHOTOS,
  links: [
    ['carton', 'juice'],
    ['stain', 'juice'],
    ['song', 'fed'],
    ['cheese', 'fed'],
  ],
  cards: [
    { id: 'juice', text: "It isn't blood." },
    { id: 'fed', text: 'Bark keeps him fed.' },
  ],
  story: { by: 'bartender', right: ['It all fits.'], wrong: ["That doesn't make sense."] },
  onSolved: [{ set: 'solved', to: true }],
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function boardFiles(board: Record<string, unknown> = BOARD): Record<string, any> {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const copy: Record<string, any> = structuredClone(files);
  copy['content/acts.json'].acts[0].goals.push({ id: 'search-flat', name: "Search Bark's flat", hidden: true });
  copy['content/rooms/pub.json'].hotspots[1].interactions[0] = { verb: 'look', effects: [board] };
  return copy;
}

function run(content: Content, start: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let state = start;
  for (const command of commands) {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  }
  return { state, events };
}

const OPEN: Command[] = [{ type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 }, { type: 'skip' }];
const STRING_ALL: Command[] = [
  { type: 'tieString', a: 'carton', b: 'stain' },
  { type: 'tieString', a: 'song', b: 'stain' },
];

function opened(flags: Record<string, boolean> = {}) {
  const content = loadContent(boardFiles());
  const start: GameState = { ...newGame(content), room: 'pub', flags: { ...newGame(content).flags, ...flags } };
  return { content, ...run(content, start, ...OPEN) };
}

describe('a deduction board with a photo not found yet', () => {
  afterEach(() => document.body.replaceChildren());

  it('is accepted with when, missing and hunt on a pin', () => {
    expect(validateContent(boardFiles()).map((p) => p.message)).toEqual([]);
  });

  it('refuses missing and hunt without when, a hunt that is no goal, and any of them off a deduction board', () => {
    const pin = (extra: Record<string, unknown>) => ({ ...BOARD, connect: [...PHOTOS.slice(0, 3), { ...PHOTOS[1], id: 'other', ...extra }] });
    const problems = (board: Record<string, unknown>) =>
      validateContent(boardFiles(board)).map((p) => `${p.field} ${p.message}`);
    expect(problems(pin({ missing: 'Where?' })).some((m) => m.includes('missing') && m.includes('needs "when"'))).toBe(true);
    expect(problems(pin({ when: [{ flag: 'x' }], hunt: 'no-such-goal' })).some((m) => m.includes('hunt'))).toBe(true);
    const plain = { connect: [PHOTOS[0], { ...PHOTOS[1], when: [{ flag: 'x' }] }], links: [['carton', 'stain']] };
    expect(problems(plain).some((m) => m.includes('when') && m.includes('needs cards'))).toBe(true);
  });

  it('opens with the photo missing, adds its hunt goal, and takes no string to it', () => {
    const { content, state, events } = opened();
    expect(state.connecting?.pins.map((p) => p.id)).toEqual(['carton', 'stain', 'song']);
    expect(state.connecting?.missing).toEqual([{ id: 'cheese', name: "Bark's fridge", missing: 'What does Bark keep at home?' }]);
    expect(events).toContainEqual({ type: 'goalAdded', goal: 'search-flat' });
    expect(holds(content, state, { shown: 'search-flat' as never })).toBe(true);
    const tied = run(content, state, { type: 'tieString', a: 'song', b: 'cheese' });
    expect(tied.state.connecting?.strung).toEqual([]);
  });

  it('tells no story while a photo is missing, however the rest are strung', () => {
    const { content, state } = opened();
    const out = run(content, state, ...STRING_ALL, { type: 'tellStory' });
    expect(out.state.connecting?.telling).toBeUndefined();
    expect(out.events.some((e) => e.type === 'storyRequested')).toBe(false);
  });

  it('once the photo is found, opens whole, adds no hunt, and can be solved', () => {
    const { content, state, events } = opened({ 'fridge-seen': true });
    expect(state.connecting?.pins.map((p) => p.id)).toContain('cheese');
    expect(state.connecting?.missing).toBeUndefined();
    expect(events.some((e) => e.type === 'goalAdded')).toBe(false);
    const out = run(
      content,
      state,
      { type: 'tieString', a: 'carton', b: 'stain' },
      { type: 'tieString', a: 'song', b: 'cheese' },
      { type: 'tellStory' },
      { type: 'storyTold', lines: null },
    );
    expect(out.state.connecting?.solved).toBe(true);
  });

  it('shows the missing photo as an empty slot with its question, and a note in place of Tell the story', () => {
    const content = loadContent(boardFiles());
    const session = new GameSession(content, { ...newGame(content), room: 'pub' }, { save: async () => {} });
    const strings = createStringsView(document, session, () => {});
    document.body.append(strings.element);
    for (const command of OPEN) session.dispatch(command);
    const slot = strings.element.querySelector<HTMLElement>('[data-missing="cheese"]');
    expect(slot?.textContent).toContain('What does Bark keep at home?');
    expect(strings.element.querySelector('[data-pin="cheese"]')).toBeNull();
    for (const command of STRING_ALL) session.dispatch(command);
    expect(strings.element.querySelector<HTMLElement>('.strings-tell')!.hidden).toBe(true);
    expect(strings.element.querySelector<HTMLElement>('.strings-wanting')!.hidden).toBe(false);
  });
});
