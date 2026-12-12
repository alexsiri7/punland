import { afterEach, describe, expect, it } from 'vitest';
import { validatePinPictures } from '../../src/assets/pictures';
import { GameSession } from '../../src/app/session';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameState, isTownClockPaused, newGame, toSave } from '../../src/domain';
import { createStringsView, pinHeads, SOLVED_MS } from '../../src/presentation/ui/strings';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { files } from './fixtures/content';
import { pictureFiles } from './support/files';

// The string board (`connect`, schema 1.66): photo pins the player ties red string between. A pair
// a link names stays tied, any other snaps; once every link is tied the board is solved, and
// closing it runs `onSolved`, then the effects after it. Closed unsolved, only those after it run.

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const cloneFiles = (): Record<string, any> => structuredClone(files);

const PINS = [
  { id: 'carton', name: 'A carton of Beet It!', picture: 'pictures/detectives-office/beet-it.webp' },
  { id: 'stain', name: 'The red on the floor', picture: 'pictures/detectives-office/paw-print.webp' },
  { id: 'song', name: 'Bark\'s cheese song', picture: 'pictures/detectives-office/cheese-song.webp' },
  { id: 'cheese', name: 'Bark\'s fridge', picture: 'pictures/detectives-office/fridge.webp' },
  { id: 'cuffs', name: 'Chewed handcuffs', picture: 'pictures/detectives-office/handcuffs.webp' },
];
const LINKS = [
  ['carton', 'stain'],
  ['song', 'cheese'],
];

/** The fixture game, the pub's bar opening the board when looked at. */
function boardContent(extra: Record<string, unknown> = {}): Record<string, unknown> {
  const copy = cloneFiles();
  copy['content/rooms/pub.json'].hotspots[1].interactions[0] = {
    verb: 'look',
    effects: [
      { say: 'Before.' },
      { connect: PINS, links: LINKS, onSolved: [{ set: 'solved', to: true }, { say: 'Solved.' }], ...extra },
      { say: 'After.' },
    ],
  };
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

/** The board opened by looking at the bar. */
function opened() {
  const content = loadContent(boardContent());
  const start: GameState = { ...newGame(content), room: 'pub' };
  const out = run(content, start, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 }, { type: 'skip' });
  return { content, ...out };
}

const said = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));

describe('a string board in content', () => {
  it('is accepted with pins, links and onSolved', () => {
    expect(validateContent(boardContent())).toEqual([]);
  });

  it('refuses a link to a pin it lacks, a pin to itself, a pair twice, a pin id twice and a bad photo path', () => {
    const copy = cloneFiles();
    copy['content/rooms/pub.json'].hotspots[1].interactions[0] = {
      verb: 'look',
      effects: [
        {
          connect: [...PINS, { id: 'carton', name: 'Again', picture: 'beet.png' }],
          links: [['carton', 'nowhere'], ['stain', 'stain'], ['song', 'cheese'], ['cheese', 'song']],
          onSolved: [{ connect: PINS, links: LINKS }],
          colour: 'red',
        },
      ],
    };
    const messages = validateContent(copy).map((p) => `${p.field}: ${p.message}`);
    expect(messages.some((m) => m.includes('connect[5].id') && m.includes('another pin'))).toBe(true);
    expect(messages.some((m) => m.includes('connect[5].picture') && m.includes('.webp'))).toBe(true);
    expect(messages.some((m) => m.includes('links[0][1]') && m.includes('not one of the board'))).toBe(true);
    expect(messages.some((m) => m.includes('links[1]') && m.includes('two different pins'))).toBe(true);
    expect(messages.some((m) => m.includes('links[3]') && m.includes('same two pins'))).toBe(true);
    expect(messages.some((m) => m.includes('onSolved[0]') && m.includes('another string board'))).toBe(true);
    expect(messages.some((m) => m.includes('colour') && m.includes('not part of a connect'))).toBe(true);
  });
});

describe("a string board's photos", () => {
  it('must each be a picture under public/', () => {
    const content = loadContent(boardContent());
    const files = new Set(['pictures/detectives-office/paw-print.webp', 'pictures/detectives-office/fridge.webp']);
    expect(validatePinPictures(content, files).map((i) => i.field)).toEqual([
      'hotspots[1].interactions[0].effects[1].connect[0].picture',
      'hotspots[1].interactions[0].effects[1].connect[2].picture',
      'hotspots[1].interactions[0].effects[1].connect[4].picture',
    ]);
  });

  it('are there for the case board: the new photos are drawn', () => {
    for (const name of ['beet-it', 'cheese-song', 'charts', 'paw-print', 'old-page', 'fridge', 'notepad', 'handcuffs']) {
      expect(pictureFiles.has(`pictures/detectives-office/${name}.webp`)).toBe(true);
    }
  });
});

describe('a string board judged at the end (check: "end", schema 1.69)', () => {
  const endBoard = () => {
    const content = loadContent(boardContent({ check: 'end' }));
    const start: GameState = { ...newGame(content), room: 'pub' };
    return { content, ...run(content, start, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 }, { type: 'skip' }) };
  };

  it('is accepted, and refuses any other check', () => {
    expect(validateContent(boardContent({ check: 'end' }))).toEqual([]);
    expect(validateContent(boardContent({ check: 'each' })).map((p) => p.message).join()).toContain('must be "end"');
  });

  it('snaps nothing until there are as many strings as links, then snaps them all if one is wrong', () => {
    const { content, state } = endBoard();
    const one = run(content, state, { type: 'tieString', a: 'carton', b: 'cheese' });
    expect(one.events).toEqual([{ type: 'stringTied', a: 'carton', b: 'cheese' }]);
    expect(one.state.connecting?.strung).toEqual([['carton', 'cheese']]);
    const two = run(content, one.state, { type: 'tieString', a: 'song', b: 'stain' });
    expect(two.events).toEqual([
      { type: 'stringTied', a: 'song', b: 'stain' },
      { type: 'stringSnapped', a: 'carton', b: 'cheese' },
      { type: 'stringSnapped', a: 'song', b: 'stain' },
    ]);
    expect(two.state.connecting?.strung).toEqual([]);
    expect(two.state.connecting?.solved).toBeUndefined();
  });

  it("moves a pin's string when it is tied again, and is solved once every string is a link", () => {
    const { content, state } = endBoard();
    const moved = run(
      content,
      state,
      { type: 'tieString', a: 'carton', b: 'cheese' },
      { type: 'tieString', a: 'carton', b: 'stain' },
    );
    expect(moved.events).toContainEqual({ type: 'stringUntied', a: 'carton', b: 'cheese' });
    expect(moved.state.connecting?.strung).toEqual([['carton', 'stain']]);
    const solved = run(content, moved.state, { type: 'tieString', a: 'cheese', b: 'song' }, { type: 'closeStrings' });
    expect(solved.events).toContainEqual({ type: 'stringsSolved' });
    expect(solved.state.flags.solved).toBe(true);
  });
});

describe('the string board in play', () => {
  it('opens after the lines before it, and holds the rest of the effects and the input', () => {
    const { content, state, events } = opened();
    expect(said(events)).toEqual(['Before.']);
    expect(events).toContainEqual({ type: 'stringsShown' });
    expect(state.connecting?.pins.map((p) => p.id)).toEqual(PINS.map((p) => p.id));
    expect(state.connecting?.tied).toEqual([]);
    expect(isTownClockPaused(state)).toBe(true);
    const walked = run(content, state, { type: 'activate', hotspot: 'door' });
    expect(walked.state).toBe(state);
  });

  it('keeps a linked pair tied either way round, and snaps any other pair', () => {
    const { content, state } = opened();
    const wrong = run(content, state, { type: 'tieString', a: 'carton', b: 'cheese' });
    expect(wrong.events).toEqual([{ type: 'stringSnapped', a: 'carton', b: 'cheese' }]);
    expect(wrong.state.connecting?.tied).toEqual([]);
    const herring = run(content, state, { type: 'tieString', a: 'cuffs', b: 'song' });
    expect(herring.events).toEqual([{ type: 'stringSnapped', a: 'cuffs', b: 'song' }]);
    const right = run(content, state, { type: 'tieString', a: 'stain', b: 'carton' });
    expect(right.events).toEqual([{ type: 'stringTied', a: 'stain', b: 'carton' }]);
    expect(right.state.connecting?.tied).toEqual([0]);
    // The same pair again, or a pin to itself, or a pin the board lacks, does nothing.
    for (const [a, b] of [['carton', 'stain'], ['song', 'song'], ['song', 'ghost']] as const) {
      const again = run(content, right.state, { type: 'tieString', a, b });
      expect(again.state).toBe(right.state);
      expect(again.events).toEqual([]);
    }
  });

  it('is solved once every link is tied, and closing it runs onSolved, then the rest', () => {
    const { content, state } = opened();
    const solved = run(content, state, { type: 'tieString', a: 'carton', b: 'stain' }, { type: 'tieString', a: 'cheese', b: 'song' });
    expect(solved.events).toContainEqual({ type: 'stringsSolved' });
    expect(solved.state.connecting?.solved).toBe(true);
    // Solved, it takes no more string.
    expect(run(content, solved.state, { type: 'tieString', a: 'cuffs', b: 'song' }).events).toEqual([]);
    const closed = run(content, solved.state, { type: 'closeStrings' }, { type: 'skip' }, { type: 'skip' });
    expect(closed.state.connecting).toBeUndefined();
    expect(closed.events).toContainEqual({ type: 'stringsClosed', solved: true });
    expect(closed.state.flags.solved).toBe(true);
    expect(said(closed.events)).toEqual(['Solved.', 'After.']);
  });

  it('closed unsolved, runs only the effects after it, and opens fresh next time', () => {
    const { content, state } = opened();
    const tied = run(content, state, { type: 'tieString', a: 'carton', b: 'stain' });
    const closed = run(content, tied.state, { type: 'closeStrings' }, { type: 'skip' });
    expect(closed.events).toContainEqual({ type: 'stringsClosed', solved: false });
    expect(closed.state.flags.solved).toBeUndefined();
    expect(said(closed.events)).toEqual(['After.']);
    const again = run(content, closed.state, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 }, { type: 'skip' });
    expect(again.state.connecting?.tied).toEqual([]);
  });

  it('is not saved: a game loaded mid-board has it closed', () => {
    const { content, state } = opened();
    expect(JSON.stringify(toSave(state, content))).not.toContain('beet-it');
  });
});

describe('the board on screen', () => {
  afterEach(() => document.body.replaceChildren());

  /** The view over a real session with the board open, timers run by hand. */
  function view() {
    const { content, state } = opened();
    const session = new GameSession(content, state, { save: async () => {} });
    const timers: { f: () => void; ms: number }[] = [];
    const strings = createStringsView(document, session, (f, ms) => timers.push({ f, ms }));
    document.body.append(strings.element);
    const pin = (id: string) => strings.element.querySelector<HTMLButtonElement>(`[data-pin="${id}"]`)!;
    const lines = (kind: string) => [...strings.element.querySelectorAll(`.strings-line.${kind}`)].map((l) => (l as SVGElement).dataset.pins);
    return { session, strings, timers, pin, lines };
  }

  it('shows each pin as a labelled photo, crooked on the cork, the first one focused', async () => {
    const { strings, pin } = view();
    await Promise.resolve();
    expect(strings.open()).toBe(true);
    expect(strings.element.getAttribute('role')).toBe('dialog');
    expect(pin('carton').getAttribute('aria-label')).toBe('A carton of Beet It!');
    expect(pin('carton').querySelector('img')?.getAttribute('src')).toBe('/pictures/detectives-office/beet-it.webp');
    expect(pin('stain').textContent).toBe('The red on the floor');
    expect(document.activeElement).toBe(pin('carton'));
  });

  it('picks a pin, then ties string to the next: a wrong pair snaps and falls, a right one stays', () => {
    const { pin, lines, timers } = view();
    pin('carton').click();
    expect(pin('carton').getAttribute('aria-pressed')).toBe('true');
    pin('cheese').click();
    expect(pin('carton').getAttribute('aria-pressed')).toBe('false');
    expect(lines('snapped')).toEqual(['carton cheese']);
    timers.shift()!.f();
    expect(lines('snapped')).toEqual([]);
    pin('stain').click();
    pin('carton').click();
    expect(lines('tied')).toEqual(['carton stain']);
    // A pin picked twice is put down again.
    pin('song').click();
    pin('song').click();
    expect(pin('song').getAttribute('aria-pressed')).toBe('false');
  });

  it('once solved, holds a moment with every string tied, then closes and the cutscene goes on', () => {
    const { session, strings, pin, timers } = view();
    pin('carton').click();
    pin('stain').click();
    pin('song').click();
    pin('cheese').click();
    expect(strings.element.querySelector('.strings-board')?.classList.contains('solved')).toBe(true);
    expect(timers.at(-1)?.ms).toBe(SOLVED_MS);
    timers.at(-1)!.f();
    expect(strings.open()).toBe(false);
    expect(session.state.flags.solved).toBe(true);
  });

  it('Escape puts the pin in hand down first, then closes the board; so does Leave', () => {
    const { session, strings, pin } = view();
    pin('song').click();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(pin('song').getAttribute('aria-pressed')).toBe('false');
    expect(strings.open()).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(strings.open()).toBe(false);
    expect(session.state.connecting).toBeUndefined();
  });

  it('lays out up to four pins in one row, more in rows, a short last row centred', () => {
    expect(pinHeads(3).map((h) => Math.round(h.x))).toEqual([17, 50, 83]);
    const six = pinHeads(6);
    expect(new Set(six.map((h) => h.y)).size).toBe(2);
    const five = pinHeads(5);
    expect(five.slice(3).map((h) => Math.round(h.x))).toEqual([33, 67]);
  });
});
