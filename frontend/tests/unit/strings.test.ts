import { afterEach, describe, expect, it } from 'vitest';
import { validatePinPictures } from '../../src/assets/pictures';
import { GameSession } from '../../src/app/session';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameState, isTownClockPaused, newGame, toSave } from '../../src/domain';
import { createStringsView, pinHeads, scatterHeads, SOLVED_MS } from '../../src/presentation/ui/strings';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { files } from './fixtures/content';
import { pictureFiles, readBytes } from './support/files';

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
    for (const name of ['beet-it', 'cheese-song', 'charts', 'paw-print', 'old-page', 'fridge', 'notepad', 'handcuffs', 'launch-flyer', 'bark-print', 'notepad-rubbing']) {
      expect(pictureFiles.has(`pictures/detectives-office/${name}.webp`)).toBe(true);
    }
    for (const name of ['launch-flyer', 'bark-print', 'notepad-rubbing']) {
      const file = `public/pictures/detectives-office/${name}.webp`;
      const bytes = readBytes(file);
      expect(bytes, file).not.toBeNull();
      const text = (from: number, to: number) => String.fromCharCode(...bytes!.slice(from, to));
      expect(text(0, 4) + text(8, 12), file).toBe('RIFFWEBP');
      expect(bytes!.length, file).toBeLessThan(600 * 1024);
      const chunk = text(12, 16);
      const u24 = (at: number) => bytes![at]! | (bytes![at + 1]! << 8) | (bytes![at + 2]! << 16);
      const size = chunk === 'VP8X'
        ? { width: u24(24) + 1, height: u24(27) + 1 }
        : { width: (bytes![26]! | (bytes![27]! << 8)) & 0x3fff, height: (bytes![28]! | (bytes![29]! << 8)) & 0x3fff };
      expect(size, file).toEqual({ width: 2048, height: 1536 });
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

  /** A drag from one pin to a point over another (or over nothing), by pointer events. */
  function dragPin(from: HTMLElement, over: Element | null, path: [number, number][] = [[40, 30]]) {
    const original = document.elementFromPoint;
    document.elementFromPoint = () => over;
    try {
      from.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: 10, clientY: 10, button: 0 }));
      for (const [x, y] of path) document.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: x, clientY: y }));
      const [x, y] = path.at(-1)!;
      document.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, clientX: x, clientY: y }));
    } finally {
      document.elementFromPoint = original;
    }
  }

  it('ties a string dragged from one pin to another, drawing it under the pointer as it goes', () => {
    const { strings, pin, lines } = view();
    const original = document.elementFromPoint;
    pin('carton').dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: 10, clientY: 10, button: 0 }));
    document.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: 40, clientY: 30 }));
    expect(strings.element.querySelector('.strings-drag')!.classList.contains('dragging')).toBe(true);
    expect(pin('carton').getAttribute('aria-pressed')).toBe('true');
    document.elementFromPoint = () => pin('stain').querySelector('img');
    document.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, clientX: 40, clientY: 30 }));
    document.elementFromPoint = original;
    expect(strings.element.querySelector('.strings-drag')!.classList.contains('dragging')).toBe(false);
    expect(lines('tied')).toEqual(['carton stain']);
  });

  it('puts the pin down when a drag ends off any pin, and a short press is still a click', () => {
    const { pin, lines } = view();
    dragPin(pin('carton'), null);
    expect(pin('carton').getAttribute('aria-pressed')).toBe('false');
    expect(lines('tied')).toEqual([]);
    // Moved less than a few pixels: no drag, so the click that follows picks it.
    dragPin(pin('carton'), pin('carton'), [[12, 11]]);
    pin('carton').click();
    expect(pin('carton').getAttribute('aria-pressed')).toBe('true');
  });

  it('puts the pin down when dragged out and back onto it, the click that follows doing nothing', () => {
    const { pin } = view();
    dragPin(pin('carton'), pin('carton'));
    pin('carton').click();
    expect(pin('carton').getAttribute('aria-pressed')).toBe('false');
    // The next click is a click again.
    pin('carton').click();
    expect(pin('carton').getAttribute('aria-pressed')).toBe('true');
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
    const cheer = strings.element.querySelector<HTMLElement>('.strings-cheer')!;
    expect(cheer.hidden).toBe(false);
    expect(cheer.textContent).toBe("That's it!");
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

// A deduction board (`connect` with `cards` and `story`, schema 1.74): the player strings photos to
// each other, every photo used, into groups; once all are strung the teller tells the story they
// make, by the AI or the board's own lines. Right is each group being all of one card's photos: the
// cards are the conclusions, hidden until it is told right. Told wrong, every string comes off.
const PHOTOS = PINS.slice(0, 4);
const CARDS = [
  { id: 'juice', text: "It isn't blood." },
  { id: 'fed', text: 'Bark keeps him fed.' },
];
const DEDUCTION = {
  links: [
    ['carton', 'juice'],
    ['stain', 'juice'],
    ['song', 'fed'],
    ['cheese', 'fed'],
  ],
  cards: CARDS,
  story: { by: 'bartender', right: ['It all fits.'], wrong: ["That doesn't make sense."] },
};

function deductionContent(extra: Record<string, unknown> = {}): Record<string, unknown> {
  const copy = boardContent();
  const effect = copy['content/rooms/pub.json' as never] as { hotspots: { interactions: { effects: Record<string, unknown>[] }[] }[] };
  effect.hotspots[1]!.interactions[0]!.effects[1] = { connect: PHOTOS, onSolved: [{ set: 'solved', to: true }], ...DEDUCTION, ...extra };
  return copy;
}

function deduction() {
  const content = loadContent(deductionContent());
  const start: GameState = { ...newGame(content), room: 'pub' };
  return { content, ...run(content, start, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 }, { type: 'skip' }) };
}

const allRight: Command[] = [
  { type: 'tieString', a: 'carton', b: 'stain' },
  { type: 'tieString', a: 'cheese', b: 'song' },
];
const allWrong: Command[] = [
  { type: 'tieString', a: 'carton', b: 'song' },
  { type: 'tieString', a: 'stain', b: 'cheese' },
];

describe('a deduction board in content (cards and story, schema 1.74)', () => {
  it('is accepted with cards, photo-to-card links and a story', () => {
    expect(validateContent(deductionContent())).toEqual([]);
  });

  it("takes a photo's says line (schema 1.80), up to a length", () => {
    const withSays = (says: string) => validateContent(deductionContent({ connect: PHOTOS.map((pin, i) => (i === 0 ? { ...pin, says } : pin)) }));
    expect(withSays('A carton of Beet It!')).toEqual([]);
    expect(withSays('x'.repeat(141)).map((p) => p.message).join()).toMatch(/at most 140 characters/);
  });

  it("takes a card's says line (schema 1.81), up to a length", () => {
    const withSays = (says: string) => validateContent(deductionContent({ cards: CARDS.map((card, i) => (i === 0 ? { ...card, says } : card)) }));
    expect(withSays('Juice, not blood.')).toEqual([]);
    expect(withSays('x'.repeat(141)).map((p) => p.message).join()).toMatch(/at most 140 characters/);
  });

  it('refuses a photo-to-photo link, a photo in no link or two, a card with fewer than two photos, a card id a pin has, no story, and a story without cards', () => {
    const messages = (extra: Record<string, unknown>) => validateContent(deductionContent(extra)).map((p) => p.message).join(' | ');
    expect(messages({ links: [['carton', 'stain'], ['song', 'fed'], ['cheese', 'fed']] })).toMatch(/must be a photo and a card/);
    expect(messages({ links: [['carton', 'fed'], ['song', 'fed'], ['cheese', 'fed']] })).toMatch(/"stain" belongs with no card.*"juice" has no photo/);
    expect(messages({ links: [...DEDUCTION.links, ['carton', 'fed']] })).toMatch(/"carton" belongs with more than one card/);
    expect(messages({ links: [['carton', 'juice'], ['stain', 'fed'], ['song', 'fed'], ['cheese', 'fed']] })).toMatch(/"juice" has one photo/);
    expect(messages({ cards: [...CARDS, { id: 'song', text: 'Again' }] })).toMatch(/another pin's or card's id/);
    expect(messages({ story: undefined })).toMatch(/is needed with cards/);
    expect(messages({ story: { by: 'nobody', right: ['a'], wrong: ['b'] } })).toMatch(/nobody/);
    expect(validateContent(boardContent({ story: DEDUCTION.story })).map((p) => p.message).join()).toContain('needs cards');
  });

  it('takes a middle photo, with no string, only with cards', () => {
    const middle = { name: 'Bark Anthony', picture: 'pictures/detectives-office/bark.webp' };
    expect(validateContent(deductionContent({ middle }))).toEqual([]);
    expect(validateContent(deductionContent({ middle: { ...middle, picture: 'bark.png' } })).map((p) => p.message).join()).toMatch(/\.webp under pictures/);
    expect(validateContent(boardContent({ middle })).map((p) => p.message).join()).toContain('needs cards');
  });
});

describe('a deduction board in play', () => {
  it('strings photos to photos only, a second tie of a pair unties it, and judges nothing until the story is asked for', () => {
    const { content, state } = deduction();
    const odd = run(content, state, { type: 'tieString', a: 'carton', b: 'juice' }, { type: 'tieString', a: 'juice', b: 'fed' });
    expect(odd.events).toEqual([]);
    const tied = run(content, state, { type: 'tieString', a: 'carton', b: 'stain' }, { type: 'tieString', a: 'stain', b: 'song' });
    expect(tied.state.connecting?.strung).toEqual([
      ['carton', 'stain'],
      ['stain', 'song'],
    ]);
    const untied = run(content, tied.state, { type: 'tieString', a: 'song', b: 'stain' });
    expect(untied.events).toEqual([{ type: 'stringUntied', a: 'song', b: 'stain' }]);
    expect(untied.state.connecting?.strung).toEqual([['carton', 'stain']]);
    // Not every photo is strung: no story yet.
    expect(run(content, untied.state, { type: 'tellStory' }).events).toEqual([]);
  });

  it('marks a tie of two photos that prove one card with that card, and no other tie (schema 1.81)', () => {
    const { content, state } = deduction();
    expect(run(content, state, { type: 'tieString', a: 'stain', b: 'carton' }).events).toEqual([
      { type: 'stringTied', a: 'stain', b: 'carton', proves: 'juice' },
    ]);
    expect(run(content, state, { type: 'tieString', a: 'stain', b: 'song' }).events).toEqual([{ type: 'stringTied', a: 'stain', b: 'song' }]);
  });

  it("asks for the story with the teller's name and the groups of photos, never the answer", () => {
    const { content, state } = deduction();
    const wrong = run(content, state, ...allWrong, { type: 'tellStory' });
    expect(wrong.events.at(-1)).toEqual({
      type: 'storyRequested',
      by: 'Bartender',
      right: false,
      groups: [{ photos: ['A carton of Beet It!', "Bark's cheese song"] }, { photos: ['The red on the floor', "Bark's fridge"] }],
    });
    const right = run(content, state, ...allRight, { type: 'tellStory' });
    expect(right.events.at(-1)).toEqual({
      type: 'storyRequested',
      by: 'Bartender',
      right: true,
      groups: [
        { photos: ['A carton of Beet It!', 'The red on the floor'], conclusion: "It isn't blood." },
        { photos: ["Bark's cheese song", "Bark's fridge"], conclusion: 'Bark keeps him fed.' },
      ],
    });
  });

  it('told wrong, every string comes off as the player tries again; told right, it is solved and closing runs onSolved', () => {
    const { content, state } = deduction();
    const wrong = run(content, state, ...allWrong, { type: 'tellStory' }, { type: 'storyTold', lines: null });
    expect(wrong.events.at(-1)).toEqual({ type: 'storyTold', by: 'Bartender', lines: ["That doesn't make sense."], right: false });
    expect(wrong.state.connecting?.strung).toHaveLength(2);
    expect(wrong.state.connecting?.solved).toBeUndefined();
    const retried = run(content, wrong.state, { type: 'retryStrings' });
    expect(retried.events.filter((e) => e.type === 'stringSnapped')).toHaveLength(2);
    expect(retried.state.connecting?.strung).toEqual([]);
    const right = run(content, retried.state, ...allRight, { type: 'tellStory' }, { type: 'storyTold', lines: ['Fed, then.', 'He lives.'] });
    expect(right.events).toContainEqual({ type: 'storyTold', by: 'Bartender', lines: ['Fed, then.', 'He lives.'], right: true });
    expect(right.events.at(-1)).toEqual({ type: 'stringsSolved' });
    expect(run(content, right.state, { type: 'closeStrings' }).state.flags.solved).toBe(true);
  });

  it('told wrong, the right strings come off with the wrong one, so nothing says which were right', () => {
    const { content, state } = deduction();
    const wrong = run(content, state, ...allRight, { type: 'tieString', a: 'stain', b: 'song' }, { type: 'tellStory' }, { type: 'storyTold', lines: null });
    expect(wrong.state.connecting?.strung).toHaveLength(3);
    const retried = run(content, wrong.state, { type: 'retryStrings' });
    expect(retried.events.filter((e) => e.type === 'stringSnapped')).toHaveLength(3);
    expect(retried.state.connecting?.strung).toEqual([]);
  });

  it('left on a wrong story, no string is kept for the next time; left before one is told, they are', () => {
    const { content, state } = deduction();
    const strung = run(content, state, ...allWrong);
    expect(Object.values(run(content, strung.state, { type: 'closeStrings' }).state.savedStrings ?? {})).toEqual([strung.state.connecting?.strung]);
    const wrong = run(content, strung.state, { type: 'tellStory' }, { type: 'storyTold', lines: null });
    expect(run(content, wrong.state, { type: 'closeStrings' }).state.savedStrings).toBeUndefined();
  });

  it("two right groups tied together are wrong: a group must be all one card's photos and no more", () => {
    const { content, state } = deduction();
    const out = run(content, state, ...allRight, { type: 'tieString', a: 'stain', b: 'song' }, { type: 'tellStory' });
    expect(out.events.at(-1)).toMatchObject({ type: 'storyRequested', right: false });
  });
});

describe('a deduction board on screen', () => {
  afterEach(() => document.body.replaceChildren());

  function view(tellStory: (ask: unknown) => Promise<string[] | null>) {
    const { content, state } = deduction();
    const session = new GameSession(content, state, { save: async () => {} });
    const asked: unknown[] = [];
    const strings = createStringsView(document, session, () => {}, {
      tellStory: (ask) => {
        asked.push(ask);
        return tellStory(ask);
      },
    });
    document.body.append(strings.element);
    const pin = (id: string) => strings.element.querySelector<HTMLButtonElement>(`[data-pin="${id}"]`)!;
    const tie = (a: string, b: string) => {
      pin(a).click();
      pin(b).click();
    };
    const tell = strings.element.querySelector<HTMLButtonElement>('.strings-tell')!;
    const story = strings.element.querySelector<HTMLElement>('.strings-story')!;
    const after = strings.element.querySelector<HTMLButtonElement>('.strings-after')!;
    return { session, strings, pin, tie, tell, story, after, asked };
  }
  const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

  it('hangs a middle photo between the photos, which no string can be tied to', () => {
    const content = loadContent(deductionContent({ middle: { name: 'Bark Anthony', picture: 'pictures/detectives-office/bark.webp' } }));
    const session = new GameSession(content, { ...newGame(content), room: 'pub' }, { save: async () => {} });
    const strings = createStringsView(document, session, () => {});
    document.body.append(strings.element);
    session.dispatch({ type: 'activate', hotspot: 'bar' });
    session.dispatch({ type: 'tick', dtMs: 10000 });
    session.dispatch({ type: 'skip' });
    expect(strings.element.hidden).toBe(false);
    const middle = strings.element.querySelector<HTMLElement>('.strings-middle')!;
    expect(middle.tagName).toBe('FIGURE');
    expect(middle.textContent).toBe('Bark Anthony');
    expect(middle.querySelector('img')!.getAttribute('src')).toBe('/pictures/detectives-office/bark.webp');
    expect(strings.element.querySelectorAll('button.strings-pin')).toHaveLength(PHOTOS.length);
    // The photos stand aside for it, wherever they are scattered.
    for (let seed = 1; seed < 40; seed++) {
      const { at } = scatterHeads(8, true, seeded(seed));
      expect(at.every((head) => head.x + 7.5 < 38 || head.x - 7.5 > 62 || head.y > 55)).toBe(true);
    }
  });

  it('shuffles and scatters the photos afresh each time it opens, never on the same spots in the same order', () => {
    const a = scatterHeads(8, true, seeded(1));
    const b = scatterHeads(8, true, seeded(2));
    expect(a.at).not.toEqual(b.at);
    // Every photo on its own spot, all on the board.
    for (const { at } of [a, b]) {
      expect(new Set(at.map((h) => `${Math.round(h.x / 10)} ${Math.round(h.y / 16)}`)).size).toBe(8);
      expect(at.every((h) => h.x > 0 && h.x < 100 && h.y >= 1 && h.y < 72)).toBe(true);
    }
    // In the page the photos run top to bottom, so the order Tab takes gives nothing away.
    const { content, state } = deduction();
    const session = new GameSession(content, state, { save: async () => {} });
    const strings = createStringsView(document, session, () => {}, undefined, seeded(7));
    const tops = [...strings.element.querySelectorAll<HTMLElement>('button.strings-pin')].map((b) => parseFloat(b.style.top));
    expect(tops.map((y) => Math.round(y / 20))).toEqual([...tops.map((y) => Math.round(y / 20))].sort((x, y) => x - y));
  });

  it('says "That\'s it!" once the story is told right', async () => {
    const { tie, tell, strings } = view(async () => null);
    const cheer = strings.element.querySelector<HTMLElement>('.strings-cheer')!;
    tie('carton', 'song');
    tie('stain', 'cheese');
    tell.click();
    await flush();
    expect(cheer.hidden).toBe(true);
    strings.element.querySelector<HTMLButtonElement>('.strings-after')!.click();
    tie('carton', 'stain');
    tie('cheese', 'song');
    tell.click();
    await flush();
    expect(cheer.hidden).toBe(false);
  });

  it("has the teller say each photo's line as it is picked up (schema 1.80)", () => {
    const content = loadContent(
      deductionContent({ connect: PHOTOS.map((pin) => (pin.id === 'carton' ? { ...pin, says: 'A carton of Beet It!, half drunk.' } : pin)) }),
    );
    const session = new GameSession(content, { ...newGame(content), room: 'pub' }, { save: async () => {} });
    const strings = createStringsView(document, session, () => {});
    document.body.append(strings.element);
    session.dispatch({ type: 'activate', hotspot: 'bar' });
    session.dispatch({ type: 'tick', dtMs: 10000 });
    session.dispatch({ type: 'skip' });
    const said = strings.element.querySelector<HTMLElement>('.strings-said')!;
    strings.element.querySelector<HTMLButtonElement>('[data-pin="stain"]')!.click();
    expect(said.hidden).toBe(true);
    strings.element.querySelector<HTMLButtonElement>('[data-pin="carton"]')!.click();
    expect(said.hidden).toBe(false);
    expect(said.querySelector('.strings-said-by')?.textContent).toBe('Bartender');
    expect(said.textContent).toBe('Bartender: A carton of Beet It!, half drunk.');
  });

  it('has the teller answer a right pair as it is tied, and say nothing to a wrong one (schema 1.81)', () => {
    const content = loadContent(
      deductionContent({ cards: CARDS.map((card) => (card.id === 'juice' ? { ...card, says: 'Juice and a carton. No blood, then.' } : card)) }),
    );
    const session = new GameSession(content, { ...newGame(content), room: 'pub' }, { save: async () => {} });
    const strings = createStringsView(document, session, () => {});
    document.body.append(strings.element);
    session.dispatch({ type: 'activate', hotspot: 'bar' });
    session.dispatch({ type: 'tick', dtMs: 10000 });
    session.dispatch({ type: 'skip' });
    const said = strings.element.querySelector<HTMLElement>('.strings-said')!;
    const tie = (a: string, b: string) => {
      strings.element.querySelector<HTMLButtonElement>(`[data-pin="${a}"]`)!.click();
      strings.element.querySelector<HTMLButtonElement>(`[data-pin="${b}"]`)!.click();
    };
    tie('carton', 'song');
    expect(said.hidden).toBe(true);
    tie('stain', 'carton');
    expect(said.hidden).toBe(false);
    expect(said.textContent).toBe('Bartender: Juice and a carton. No blood, then.');
  });

  it('never pins up the cards, and shows Tell the story only once every photo is strung', () => {
    const { pin, tie, tell } = view(async () => null);
    expect(pin('juice')).toBeNull();
    tie('carton', 'stain');
    tie('stain', 'song');
    expect(tell.hidden).toBe(true);
    tie('cheese', 'song');
    expect(tell.hidden).toBe(false);
  });

  it("tells a wrong story from the AI's lines, then Try again takes every string off to start again", async () => {
    const { tie, tell, story, after, asked, session } = view(async () => ['The fridge proves it.', "No, that doesn't make sense."]);
    tie('carton', 'song');
    tie('stain', 'cheese');
    tell.click();
    expect(story.hidden).toBe(false);
    expect(asked).toHaveLength(1);
    await flush();
    expect(story.querySelector('.strings-teller')?.textContent).toBe('Bartender');
    expect([...story.querySelectorAll('.strings-story-lines p')].map((p) => p.textContent)).toEqual([
      'The fridge proves it.',
      "No, that doesn't make sense.",
    ]);
    expect(after.textContent).toBe('Try again');
    after.click();
    expect(story.hidden).toBe(true);
    expect(tell.hidden).toBe(true);
    expect(session.state.connecting?.strung).toEqual([]);
  });

  it("without the AI, tells the board's own right lines, and Go on closes it solved", async () => {
    const { pin, tie, tell, story, after, strings, session } = view(async () => null);
    tie('carton', 'stain');
    tie('cheese', 'song');
    tell.click();
    await flush();
    expect(story.querySelector('.strings-story-lines')?.textContent).toBe('It all fits.');
    // The conclusions are never pinned up, even told right: the story tells them.
    expect(pin('juice')).toBeNull();
    expect(after.textContent).toBe('Go on');
    after.click();
    expect(strings.open()).toBe(false);
    expect(session.state.flags.solved).toBe(true);
  });
});

/** A seeded stand-in for Math.random (mulberry32), so a scatter can be checked. */
function seeded(seed: number): () => number {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
