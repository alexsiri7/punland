import { afterEach, describe, expect, it } from 'vitest';
import { validatePinPictures } from '../../src/assets/pictures';
import { GameSession } from '../../src/app/session';
import { loadContent, validateContent } from '../../src/content';
import { type GameState, newGame, shuffledShapes, withSocketShapes } from '../../src/domain';
import { ampLayout, CHART, hookPoints, pinLabel } from '../../src/presentation/ui/cables';
import { createStringsView, SAID_MS, SOLVED_MS } from '../../src/presentation/ui/strings';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { files } from './fixtures/content';

// A patch bay (`connect` with `look: "cables"`, schema 1.78): leads hanging from a rail, plugged
// into sockets on the amps marked only with shapes. With `shuffle` the shapes (and where the
// sockets sit) change every game, and `{socket:<pin>}` in a line reads as the shape this game.
// `onWrong` and `onRight` are the player's lines as a plug sparks out or goes in.

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const cloneFiles = (): Record<string, any> => structuredClone(files);

const PINS = [
  { id: 'lead-bass', name: 'BASS lead' },
  { id: 'lead-mains', name: 'MAINS lead' },
  { id: 'socket-1', name: 'A socket', socket: 'triangle' },
  { id: 'socket-2', name: 'A socket', socket: 'square' },
];
const LINKS = [
  ['lead-bass', 'socket-1'],
  ['lead-mains', 'socket-2'],
];

/** The fixture game, the pub's bar opening the patch bay when looked at. */
function bayContent(extra: Record<string, unknown> = {}, pins: unknown[] = PINS): Record<string, unknown> {
  const copy = cloneFiles();
  copy['content/rooms/pub.json'].hotspots[1].interactions[0] = {
    verb: 'look',
    effects: [
      {
        connect: pins,
        look: 'cables',
        links: LINKS,
        onRight: "That's it!",
        onWrong: "Ouch! That wasn't it. I'll try again.",
        onSolved: [{ say: 'Bass on {socket:socket-1}, mains on {socket:socket-2}.' }],
        ...extra,
      },
    ],
  };
  return copy;
}

function run(start: GameState, content: ReturnType<typeof loadContent>, ...commands: Command[]) {
  const events: GameEvent[] = [];
  let state = start;
  for (const command of commands) {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  }
  return { state, events };
}

describe('a patch bay in content', () => {
  it('is accepted with leads, sockets with shapes and no pictures, shuffle and the two lines', () => {
    expect(validateContent(bayContent({ shuffle: true }))).toEqual([]);
  });

  it('needs pictures on a board of photos, and takes sockets and shuffle only on a patch bay', () => {
    const copy = bayContent({ look: undefined, shuffle: true });
    const messages = validateContent(copy).map((p) => `${p.field}: ${p.message}`);
    expect(messages.some((m) => m.includes('connect[0].picture'))).toBe(true);
    expect(messages.some((m) => m.includes('connect[2].socket') && m.includes('cables'))).toBe(true);
    expect(messages.some((m) => m.includes('shuffle') && m.includes('cables'))).toBe(true);
  });

  it('refuses an unknown look or shape, a bay with no sockets, and {socket:} naming no socket', () => {
    const bad = bayContent({ look: 'wires' });
    expect(validateContent(bad).some((p) => p.field.endsWith('.look'))).toBe(true);
    const shape = bayContent({}, [...PINS.slice(0, 3), { id: 'socket-2', name: 'A socket', socket: 'blob' }]);
    expect(validateContent(shape).some((p) => p.field.endsWith('connect[3].socket') && p.message.includes('triangle'))).toBe(true);
    const leads = bayContent({ links: [['lead-bass', 'lead-mains']] }, PINS.slice(0, 2));
    expect(validateContent(leads).some((p) => p.message.includes('both leads and sockets'))).toBe(true);
    const named = bayContent({ onSolved: [{ say: 'Into the {socket:socket-9}.' }] });
    expect(validateContent(named).some((p) => p.message.includes('{socket:socket-9}'))).toBe(true);
  });

  it('needs no picture under public/ for a lead or socket', () => {
    const content = loadContent(bayContent());
    expect(validatePinPictures(content, new Set())).toEqual([]);
  });
});

describe('a shuffled patch bay', () => {
  const sockets = PINS.slice(2).map((p) => p.id);
  const shapes = ['triangle', 'square', 'circle', 'star'] as const;

  it('shows the same shapes for the same seed, other shapes for other seeds, never as written', () => {
    const ids = ['s1', 's2', 's3', 's4'];
    expect(shuffledShapes(ids, shapes, 7)).toEqual(shuffledShapes(ids, shapes, 7));
    const seen = new Set<string>();
    for (let seed = 1; seed <= 30; seed++) {
      const out = shuffledShapes(ids, shapes, seed);
      expect([...out].sort()).toEqual([...shapes].sort());
      expect(out).not.toEqual([...shapes]);
      seen.add(out.join());
    }
    expect(seen.size).toBeGreaterThan(5);
    // Without a seed, as written.
    expect(shuffledShapes(sockets, ['triangle', 'square'], undefined)).toEqual(['triangle', 'square']);
  });

  it('opens with the shuffled shapes, and the line names each socket by the shape it shows', () => {
    const content = loadContent(bayContent({ shuffle: true }));
    const start: GameState = { ...newGame(content), room: 'pub', weekSeed: 1234 };
    const opened = run(start, content, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 });
    const board = opened.state.connecting!;
    const shown = withSocketShapes(PINS as never, true, 1234);
    expect(board.pins.filter((p) => p.socket)).toEqual(shown.filter((p) => p.socket));
    const shapeOf = (id: string) => board.pins.find((p) => p.id === id)!.socket;
    // Two shapes, shuffled: the triangle and the square have swapped.
    expect(shapeOf('socket-1')).toBe('square');
    const solved = run(opened.state, content, { type: 'tieString', a: 'lead-bass', b: 'socket-1' }, { type: 'tieString', a: 'socket-2', b: 'lead-mains' }, { type: 'closeStrings' }, { type: 'tick', dtMs: 10000 });
    const lines = solved.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(lines).toContain(`Bass on ${shapeOf('socket-1')}, mains on ${shapeOf('socket-2')}.`);
  });

  it('gives a new game a seed, so the shapes are shuffled from the start', () => {
    const content = loadContent(bayContent({ shuffle: true }));
    expect(newGame(content).weekSeed).toBeTypeOf('number');
  });
});

describe('the patch bay on screen', () => {
  afterEach(() => document.body.replaceChildren());

  function view() {
    const content = loadContent(bayContent());
    const start: GameState = { ...newGame(content), room: 'pub' };
    const { state } = run(start, content, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 });
    const session = new GameSession(content, state, { save: async () => {} });
    const timers: { f: () => void; ms: number }[] = [];
    const strings = createStringsView(document, session, (f, ms) => timers.push({ f, ms }));
    document.body.append(strings.element);
    const pin = (id: string) => strings.element.querySelector<SVGGElement>(`[data-pin="${id}"]`)!;
    const click = (id: string) => pin(id).dispatchEvent(new MouseEvent('click', { bubbles: true }));
    const said = () => strings.element.querySelector<HTMLElement>('.strings-said')!;
    return { session, strings, timers, pin, click, said };
  }

  it('draws the leads hanging and the sockets by their shapes, with no photos, the first lead focused', async () => {
    const { strings, pin } = view();
    await Promise.resolve();
    expect(strings.open()).toBe(true);
    expect(strings.element.querySelector('img')).toBeNull();
    expect(pin('lead-bass').getAttribute('role')).toBe('button');
    expect(pin('lead-bass').getAttribute('aria-label')).toBe('BASS lead');
    expect(pin('lead-bass').classList.contains('hanging')).toBe(true);
    expect(pin('lead-bass').textContent).toBe('BASS LEAD');
    expect(pin('socket-1').getAttribute('aria-label')).toBe('Triangle socket');
    expect(document.activeElement).toBe(pin('lead-bass'));
  });

  it('plugs a lead into a socket: a right one stays in with "That\'s it!", a wrong one sparks out with the wrong line', () => {
    const { click, pin, said, timers } = view();
    click('lead-bass');
    click('socket-2');
    expect(pin('lead-bass').classList.contains('hanging')).toBe(true);
    expect(document.querySelector('.cables-spark')).not.toBeNull();
    expect(said().hidden).toBe(false);
    expect(said().textContent).toBe("Ouch! That wasn't it. I'll try again.");
    click('socket-1');
    click('lead-bass');
    expect(pin('lead-bass').classList.contains('plugged')).toBe(true);
    expect(said().textContent).toBe("That's it!");
    // The line goes after a moment, and only the last one's timer hides it.
    const hide = timers.filter((t) => t.ms === SAID_MS);
    for (const t of hide) t.f();
    expect(said().hidden).toBe(true);
  });

  it('picks up a second lead in place of the first, and never ties a lead to a lead', () => {
    const { click, pin, session } = view();
    click('lead-bass');
    click('lead-mains');
    expect(pin('lead-bass').getAttribute('aria-pressed')).toBe('false');
    expect(pin('lead-mains').getAttribute('aria-pressed')).toBe('true');
    expect(session.state.connecting!.tied).toEqual([]);
  });

  it('once every lead is in, the lights come on and the bay closes by itself', () => {
    const { click, strings, timers, session } = view();
    click('lead-bass');
    click('socket-1');
    click('lead-mains');
    click('socket-2');
    expect(strings.element.querySelectorAll('.cables-light.on').length).toBeGreaterThan(0);
    timers.find((t) => t.ms === SOLVED_MS)!.f();
    expect(session.state.connecting).toBeUndefined();
  });
});

describe('a patch bay judged at the end, with coloured leads and its chart (schema 1.79)', () => {
  afterEach(() => document.body.replaceChildren());
  const COLOURED = [
    { id: 'lead-bass', name: 'BASS lead', cable: 'red' },
    { id: 'lead-mains', name: 'MAINS lead', cable: 'yellow' },
    PINS[2],
    PINS[3],
  ];

  function open(extra: Record<string, unknown>) {
    const content = loadContent(bayContent({ check: 'end', ...extra }, COLOURED));
    const start: GameState = { ...newGame(content), room: 'pub' };
    const { state } = run(start, content, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 });
    const session = new GameSession(content, state, { save: async () => {} });
    const timers: { f: () => void; ms: number }[] = [];
    const strings = createStringsView(document, session, (f, ms) => timers.push({ f, ms }));
    document.body.append(strings.element);
    const click = (id: string) => strings.element.querySelector(`[data-pin="${id}"]`)!.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    const said = () => strings.element.querySelector<HTMLElement>('.strings-said')!;
    return { session, strings, click, said, timers };
  }

  it('says nothing for a wrong plug until every lead is in, then every plug pops out with the wrong line', () => {
    const { session, click, said, strings } = open({});
    click('lead-bass');
    click('socket-2');
    expect(said().hidden).toBe(true);
    expect(strings.element.querySelector('.cables-spark')).toBeNull();
    click('lead-mains');
    click('socket-1');
    expect(said().textContent).toBe("Ouch! That wasn't it. I'll try again.");
    expect(session.state.connecting!.strung).toEqual([]);
  });

  it('plugs a lead dragged onto a socket', () => {
    const { session, strings } = open({});
    const lead = strings.element.querySelector('[data-pin="lead-bass"]')!;
    const socket = strings.element.querySelector('[data-pin="socket-1"]')!;
    const original = document.elementFromPoint;
    document.elementFromPoint = () => socket;
    lead.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: 10, clientY: 10, button: 0 }));
    document.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: 60, clientY: 80 }));
    document.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, clientX: 60, clientY: 80 }));
    document.elementFromPoint = original;
    expect(session.state.connecting!.strung).toEqual([['lead-bass', 'socket-1']]);
  });

  it('all in right, says the right line once and is solved', () => {
    const { session, click, said } = open({});
    click('lead-bass');
    click('socket-1');
    expect(said().hidden).toBe(true);
    click('lead-mains');
    click('socket-2');
    expect(said().textContent).toBe("That's it!");
    expect(session.state.connecting!.solved).toBe(true);
  });

  it('waits for every lead even when it has fewer links, as a board without the manual does', () => {
    const { session, click } = open({ links: [['lead-bass', 'socket-1']] });
    click('lead-bass');
    click('socket-1');
    expect(session.state.connecting!.strung).toHaveLength(1);
    click('lead-mains');
    click('socket-2');
    // A plug in a socket no link names: wrong, so every plug pops out.
    expect(session.state.connecting!.solved).toBeUndefined();
    expect(session.state.connecting!.strung).toEqual([]);
  });

  it('colours each lead, and pins the chart beside the amps: each link a coloured shape, no words', () => {
    const { strings } = open({ chart: true });
    expect(strings.element.querySelector('[data-pin="lead-mains"]')!.classList.contains('cable-yellow')).toBe(true);
    const chart = strings.element.querySelector('.cables-chart')!;
    expect(chart.getAttribute('aria-label')).toBe('Hook-up chart: red triangle, yellow square');
    expect([...chart.querySelectorAll('.cables-chart-shape')].map((s) => s.getAttribute('class'))).toEqual([
      'cables-chart-shape chart-red',
      'cables-chart-shape chart-yellow',
    ]);
    expect(chart.textContent).toBe('HOOK-UP');
  });

  it('refuses a colour on a socket or an unknown one, and a chart off a patch bay', () => {
    const socketColour = bayContent({}, [...COLOURED.slice(0, 3), { ...PINS[3], cable: 'red' }]);
    expect(validateContent(socketColour).some((p) => p.field.endsWith('connect[3].cable'))).toBe(true);
    const unknown = bayContent({}, [{ ...COLOURED[0], cable: 'pink' }, ...COLOURED.slice(1)]);
    expect(validateContent(unknown).some((p) => p.field.endsWith('connect[0].cable') && p.message.includes('red'))).toBe(true);
    const photos = bayContent({ look: undefined, chart: true }, PINS.map((p) => ({ id: p.id, name: p.name, picture: 'pictures/detectives-office/fridge.webp' })));
    expect(validateContent(photos).some((p) => p.field.endsWith('.chart'))).toBe(true);
  });
});

describe('the patch bay laid out', () => {
  it('hangs the leads evenly along the rail, and splits more than three sockets between two amps', () => {
    expect(hookPoints(4).map((p) => p.x)).toEqual([32, 64, 96, 128]);
    expect(ampLayout(3).amps).toHaveLength(1);
    const four = ampLayout(4);
    expect(four.amps).toHaveLength(2);
    expect(four.sockets.slice(0, 2).every((s) => s.x < 78)).toBe(true);
    expect(four.sockets.slice(2).every((s) => s.x > 82)).toBe(true);
    expect(pinLabel({ id: 's', name: 'A socket', socket: 'star' })).toBe('Star socket');
    // With a chart the amps make room for it on the right.
    expect(ampLayout(4, true).amps.every((a) => a.x + a.width < CHART.x)).toBe(true);
  });
});
