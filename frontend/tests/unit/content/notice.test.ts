import { describe, expect, it } from 'vitest';
import { notice } from '../../../src/app/notice';
import { patrols } from '../../../src/app/patrol';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { FIDGET_MAX_MS, FIDGETS, GREET_M, GREETINGS, newGame } from '../../../src/domain';
import { FakeRenderer } from '../fakes/renderer';

// Issue #731: NPCs notice the player. They glance at him when he is near or points at them, greet
// him once a visit when they know him, fidget instead of standing frozen, chatter at their tables
// and look at whoever is talking. All seeded, never Math.random.

const at = (x: number, y: number) => ({ x, y });

describe('noticing in the pub (app)', () => {
  const content = loadContent();
  const goat = content.rooms.pub!.hotspots.find((h) => h.id === 'regular-goat')!;
  const goatAt = (goat.target as { at: { x: number; y: number } }).at;

  function start(
    over: { at?: { x: number; y: number }; talked?: string[]; still?: boolean; followers?: number; act?: string; worn?: string[]; partner?: string } = {},
  ) {
    const game = newGame(content);
    const state = {
      ...game,
      // Famous by default: everyone turns to look at him (schema 1.85).
      stats: { ...game.stats, followers: over.followers ?? 1000 },
      ...(over.act !== undefined && { act: over.act }),
      ...(over.worn !== undefined && { worn: over.worn }),
      room: 'pub',
      at: over.at ?? at(-5, -0.5),
      cue: null,
      hidden: false,
      met: Object.fromEntries((over.talked ?? []).map((c) => [c, { how: 'talked' as const, room: 'pub' }])),
    };
    const session = new GameSession(content, state, { save: async () => {} });
    const renderer = new FakeRenderer();
    const rounds = patrols(session, renderer);
    const noticing = notice(session, renderer, rounds, () => over.still ?? false, () => over.partner ?? null);
    rounds.shown();
    noticing.shown();
    const frames = (ms: number, each = 100) => {
      for (let t = 0; t < ms; t += each) {
        rounds.frame(each);
        noticing.frame(each);
      }
    };
    const moveTo = (to: { x: number; y: number }) => {
      (session as unknown as { current: { at: { x: number; y: number } } }).current = { ...session.state, at: to };
    };
    return { session, renderer, frames, moveTo, noticing };
  }

  const glances = (r: FakeRenderer, who: string) => r.calls.flatMap((c) => (c.method === 'glance' && c.hotspot === who ? [c.toward] : []));
  const gestures = (r: FakeRenderer, who: string) => r.calls.flatMap((c) => (c.method === 'gesture' && c.who === who ? [c.clip] : []));

  it('a regular at the bar turns its head to the player walking up, and back as he walks away', () => {
    const { renderer, frames, moveTo } = start();
    frames(200);
    expect(glances(renderer, 'regular-goat')).not.toContain('player');
    moveTo({ x: goatAt.x, y: goatAt.y + 1 });
    frames(200);
    expect(glances(renderer, 'regular-goat').at(-1)).toBe('player');
    moveTo(at(-5, -0.5));
    frames(200);
    expect(glances(renderer, 'regular-goat').at(-1)).not.toBe('player');
  });

  // Schema 1.85: the townsfolk turn to look at him as he walks by only as he gets famous.
  const lookers = (over: Parameters<typeof start>[0]) => {
    const { renderer, frames, moveTo } = start(over);
    const regulars = content.rooms.pub!.hotspots.filter((h) => h.id.startsWith('regular-'));
    let looked = 0;
    for (const h of regulars) {
      const { at: spot } = h.target as { at: { x: number; y: number } };
      moveTo({ x: spot.x, y: spot.y + 1 });
      frames(200);
      if (glances(renderer, h.id).at(-1) === 'player') looked++;
      moveTo(at(-5, -0.5));
      frames(200);
    }
    return looked;
  };

  it('nobody turns to look at the player walking by before he is known', () => {
    expect(lookers({ followers: 0 })).toBe(0);
  });

  it('once he is famous, the townsfolk turn to look at him walking by', () => {
    expect(lookers({ followers: 1000 })).toBeGreaterThan(0);
  });

  it('nobody turns to look at him in Act 3, or in his disguise, however famous', () => {
    expect(lookers({ act: '3' })).toBe(0);
    expect(lookers({ worn: ['incognito-glasses'] })).toBe(0);
  });

  it('one he is not famous to still looks at him while he points at it', () => {
    const { renderer, frames, noticing } = start({ followers: 0 });
    noticing.hovered('regular-goat');
    frames(200);
    expect(glances(renderer, 'regular-goat').at(-1)).toBe('player');
  });

  it('one the player has lines with looks at him, not at its companion or at who speaks nearby', () => {
    // Playtest (2026-12-27): "characters not looking at each other in chats".
    const crows = content.rooms.pub!.hotspots.filter((h) => /-crow$/.test(h.id)).map((h) => h.id);
    expect(crows.length).toBeGreaterThan(1);
    for (const partner of crows) {
      const { renderer, frames } = start({ followers: 0, partner });
      frames(5000);
      expect(new Set(glances(renderer, partner).filter((toward) => toward !== null))).toEqual(new Set(['player']));
    }
  });

  it('a character he has talked to greets him once, with a nod or a wave, as he comes up', () => {
    const { renderer, frames, moveTo } = start({ talked: ['pub-regular-goat'] });
    frames(200);
    expect(gestures(renderer, 'regular-goat')).toEqual([]);
    moveTo({ x: goatAt.x, y: goatAt.y + GREET_M - 0.5 });
    frames(500);
    const greeted = gestures(renderer, 'regular-goat');
    expect(greeted).toHaveLength(1);
    expect(GREETINGS).toContain(greeted[0]);
    // Away and back again in the same visit: no second greeting.
    moveTo(at(-5, -0.5));
    frames(200);
    moveTo({ x: goatAt.x, y: goatAt.y + 1 });
    frames(500);
    expect(gestures(renderer, 'regular-goat')).toHaveLength(1);
  });

  it('a stranger does not greet him', () => {
    const { renderer, frames, moveTo } = start();
    moveTo({ x: goatAt.x, y: goatAt.y + 1 });
    frames(500);
    expect(gestures(renderer, 'regular-goat')).toEqual([]);
  });

  it('a standing character with nothing to do does not stand frozen in idle', () => {
    const { renderer, frames } = start();
    // Melonia comes and goes: long enough for a few of her stays.
    frames(FIDGET_MAX_MS * 12);
    const played = gestures(renderer, 'melonia');
    expect(played.length).toBeGreaterThanOrEqual(2);
    for (const clip of played) expect(FIDGETS.map((f) => f.clip as string)).toContain(clip);
  });

  it('the bartender serves bar patrons and still fidgets while idle between orders', () => {
    const { renderer, frames } = start();
    frames(FIDGET_MAX_MS * 3);
    const played = gestures(renderer, 'bartender');
    const fidgetSet = new Set<string>(FIDGETS.map((f) => f.clip));
    expect(played).toContain('give');
    expect(played.filter((c) => fidgetSet.has(c)).length).toBeGreaterThanOrEqual(1);
  });

  it('paired seated diners in the pub chat, glance at each other, and match their table props', () => {
    const { renderer, frames } = start();
    // Run long enough for both bartender (bar stools) and Dolly (floor tables) to deliver orders.
    frames(240_000);
    const clipsOf = (who: string) =>
      renderer.calls.flatMap((c) => (c.method === 'play' && c.who === who ? [c.clip] : []));
    const goatClips = clipsOf('regular-goat');
    const leekClips = clipsOf('regular-leek');
    expect([...goatClips, ...leekClips].some((c) => c === 'chat' || c === 'laugh')).toBe(true);
    // They look at each other as companions at the bar.
    expect(glances(renderer, 'regular-goat')).toContain('regular-leek');
    expect(glances(renderer, 'regular-leek')).toContain('regular-goat');
    // Left banquette group (badger + fox): Foxy Chipps orders plate-of-chips, so eats when served.
    const foxClips = clipsOf('regular-fox');
    expect(foxClips.some((c) => c === 'chat' || c === 'laugh')).toBe(true);
    expect(foxClips).toContain('eat');
  });

  it('a lone seated patron fidgets gently while waiting for service instead of sitting frozen', () => {
    const { renderer, frames } = start();
    // Frank Sinatrout sits alone at high1_1; while waiting for Dolly to reach him he fidgets softly.
    frames(FIDGET_MAX_MS * 2);
    const played = gestures(renderer, 'frank-sinatrout');
    expect(played.length).toBeGreaterThanOrEqual(1);
    for (const clip of played) expect(['nod', 'shrug', 'listen']).toContain(clip);
  });

  it('with reduced motion, it only glances: no greetings, fidgets or table chatter', () => {
    const { renderer, frames, moveTo } = start({ talked: ['pub-regular-goat'], still: true });
    moveTo({ x: goatAt.x, y: goatAt.y + 1 });
    frames(FIDGET_MAX_MS * 2);
    expect(glances(renderer, 'regular-goat')).toContain('player');
    // None of its own once-clips (a round's own stop clips are app/patrol.ts's, as before).
    const noticed = new Set<string>([...GREETINGS, ...FIDGETS.map((f) => f.clip)]);
    expect(renderer.calls.filter((c) => c.method === 'gesture' && noticed.has(c.clip))).toEqual([]);
    // A customer drinking what it ordered is table service's (app/patrol.ts), not noticing.
    const customers = new Set<string>(content.rooms.pub!.hotspots.flatMap((h) => ('orders' in h.target && h.target.orders?.length ? [h.id] : [])));
    const chatter = renderer.calls.flatMap((c) => (c.method === 'play' && (c.clip === 'chat' || c.clip === 'laugh' || c.clip === 'drink') ? [c] : []));
    expect(chatter.filter((c) => !(c.clip === 'drink' && customers.has(c.who)))).toEqual([]);
  });
});
