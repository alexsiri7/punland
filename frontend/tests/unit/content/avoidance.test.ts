import { describe, expect, it } from 'vitest';
import { patrols } from '../../../src/app/patrol';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { type FloorPoint, newGame, walkSpace } from '../../../src/domain';
import { FakeRenderer } from '../fakes/renderer';

// Scenes spec, "Local avoidance" (#521): every walker, player included, steers smoothly round
// other moving characters to stay KEEP_APART_M (0.8 m) apart while staying on the floor and
// outside static footprints, falling back to wait-and-re-plan only when steering cannot find a way.

/** A seeded random number generator, so a random evening is the same every run. */
const mulberry32 = (seed: number) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
};

const space = walkSpace('metres');
const distM = (a: FloorPoint, b: FloorPoint) => {
  const [p, q] = [space.from(a), space.from(b)];
  return Math.hypot(p.x - q.x, p.y - q.y);
};

describe('player avoids patroller (app integration)', () => {
  it('walking to the bartender in the real pub arrives promptly even when Russell Caw wakes up mid-walk', () => {
    // Russell Caw alone, so any pause is his doing: walks that meet Dolly Partridge on her serving
    // rounds are the next test's.
    const loaded = loadContent();
    const pubAll = loaded.rooms.pub!;
    const pub = { ...pubAll, hotspots: pubAll.hotspots.filter((h) => h.id !== 'dolly-partridge') };
    const content = { ...loaded, rooms: { ...loaded.rooms, pub } };
    // The pub's other visitors come and go at random times: seed them, so every run is the same.
    const seeded = () => {
      let s = 2654435761;
      return () => {
        s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
        return s / 2 ** 32;
      };
    };
    const runPubWalk = (delayMs: number, dt = 33) => {
      const state = {
        ...newGame(content),
        room: 'pub',
        act: '1',
        at: { ...pub.start },
        flags: { 'talked-third-crow': true },
      };
      const renderer = new FakeRenderer();
      const session = new GameSession(content, state, { save: async () => {} });
      const rounds = patrols(session, renderer, seeded());
      session.locate = (h) => rounds.where(h);
      rounds.shown();

      // `delayMs` counts from when Russell Caw is back home and stands for his pause: walked in on,
      // characters on rounds set off within moments (#723), so his first pause is not a whole one.
      const home = pub.hotspots.find((h) => h.id === 'third-crow')!.target as { at: { x: number; y: number } };
      const away = (limit: number) => {
        const p = rounds.where('third-crow');
        return p !== null && Math.hypot(p.x - home.at.x, p.y - home.at.y) > limit;
      };
      for (let t = 0; t < 60_000 && !away(0.5); t += dt) rounds.frame(dt);
      for (let t = 0; t < 60_000 && away(0.01); t += dt) rounds.frame(dt);
      for (let t = 0; t < delayMs; t += dt) rounds.frame(dt);
      session.dispatch({ type: 'activate', hotspot: 'bartender' });

      let walkMs = 0;
      let maxWaited = 0;
      for (let t = 0; t < 10_000 && session.state.walk; t += dt) {
        const others = rounds.walkers(session.state.walk.then?.hotspot);
        session.dispatch({ type: 'tick', dtMs: dt, ...(others.length > 0 ? { others } : {}) });
        rounds.frame(dt);
        walkMs += dt;
        if (session.state.walk?.waited) maxWaited = Math.max(maxWaited, session.state.walk.waited);
      }
      return { session, walkMs, maxWaited };
    };

    const unobstructed = runPubWalk(0);
    expect(unobstructed.session.state.talking).toBe('bartender');

    // Critical window (1200..2600 ms): Russell Caw's 4.2 s pause ends right as Paws passes near
    // (1.92, -1.78) on the way to the bartender at (2.7, -1.85). Paws must arrive promptly without
    // recoiling or stalling in a multi-second waltz.
    for (const delayMs of [1200, 1300, 1400, 1500, 1600, 1700, 1800, 1900, 2000, 2200, 2400, 2600]) {
      const res = runPubWalk(delayMs);
      expect(res.session.state.walk).toBeNull();
      expect(res.session.state.talking).toBe('bartender');
      expect(res.walkMs, `after ${delayMs} ms`).toBeLessThanOrEqual(unobstructed.walkMs + 700);
      // At most a single frame's pause to let him by.
      expect(res.maxWaited, `after ${delayMs} ms`).toBeLessThanOrEqual(33);
    }

    // Also holds across the rest of Russell Caw's patrol loop.
    for (const delayMs of [4500, 7000, 9250, 12_000, 18_000]) {
      const res = runPubWalk(delayMs);
      expect(res.session.state.walk).toBeNull();
      expect(res.session.state.talking).toBe('bartender');
      expect(res.walkMs).toBeLessThanOrEqual(4500);
    }
    // Eighteen simulated walks through the whole pub: about 5 s of CPU on CI, over vitest's default timeout.
  }, 30_000);

  // Scenes spec, scenario "Meeting a character head-on along the bar" (#725). One seeded evening in
  // the real pub, Paws walking to the bar and back all the while, so the walks meet Dolly Partridge
  // at every phase of her rounds.
  it.each([303, 606])('meeting Dolly Partridge head-on along the bar, Paws is not held up (seed %i)', (seed) => {
    const content = loadContent();
    const pub = content.rooms.pub!;
    const state = { ...newGame(content), room: 'pub', act: '1', at: { ...pub.start }, flags: { 'talked-third-crow': true } };
    const session = new GameSession(content, state, { save: async () => {} });
    const random = mulberry32(seed);
    const rounds = patrols(session, new FakeRenderer(), random);
    session.locate = (h) => rounds.where(h);
    rounds.shown();

    const walkTimes: number[] = [];
    let maxWaited = 0;
    let metDolly = 0;
    for (let i = 0; i < 24; i++) {
      const pauseMs = 300 + random() * 1500;
      for (let t = 0; t < pauseMs; t += 100) rounds.frame(100);
      session.dispatch({ type: 'walk', to: i % 2 === 0 ? { x: 2.7, y: -1.85 } : { ...pub.start } });
      let walkMs = 0;
      let nearDolly = false;
      for (; walkMs < 10_000 && session.state.walk; walkMs += 33) {
        session.dispatch({ type: 'tick', dtMs: 33, others: rounds.walkers() });
        rounds.frame(33);
        const dolly = rounds.where('dolly-partridge');
        if (dolly && distM(space.to(dolly), space.to(session.state.at)) < 1.5) nearDolly = true;
        maxWaited = Math.max(maxWaited, session.state.walk?.waited ?? 0);
      }
      if (nearDolly) metDolly++;
      walkTimes.push(walkMs);
    }

    expect(metDolly).toBeGreaterThanOrEqual(6);
    expect(Math.max(...walkTimes)).toBeLessThanOrEqual(Math.min(...walkTimes) + 1200);
    expect(maxWaited).toBeLessThan(1200);
  }, 30_000);
});
