import { describe, expect, it } from 'vitest';
import { patrols } from '../../../src/app/patrol';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import {
  type FloorPoint,
  newGame,
  optimizeMeetingPair,
  optimizeTalkSpot,
  placedAt,
  sampleRailStops,
  talkSightline,
  walkSpace,
} from '../../../src/domain';
import { apply, CHAT_DISTANCE } from '../../../src/rules';
import { FakeRenderer } from '../fakes/renderer';

describe('talk-spot & meeting-pair optimization (unobstructed conversations)', () => {
  const content = loadContent();

  it('pub: bartender serving behind seated bar patrons slides along the bar to meet Paws cleanly', () => {
    const pub = content.rooms.pub!;
    const space = walkSpace(pub.units);
    const floor = pub.walkable.map((p) => space.to(p));
    const gap = CHAT_DISTANCE[pub.units];

    // Real pub patrons seated along the bar in front of stools 1..3.
    const blockers = ['regular-goat', 'regular-leek'].map((id) => {
      const h = pub.hotspots.find((x) => x.id === id)!;
      return { ...(h.target as { at: FloorPoint }).at };
    });

    // Bartender is currently behind regular-goat at bar-stool-2 (x = 1.62, z = -3.2).
    const bartenderAt = { x: 1.62, y: -3.2 };
    const railStops = sampleRailStops(
      [
        { x: 1.08, y: -3.2 },
        { x: 1.62, y: -3.2 },
        { x: 2.16, y: -3.2 },
        { x: 2.7, y: -3.2 },
        { x: 2.9, y: -3.2 },
        { x: 3.24, y: -3.2 },
      ],
      0.35,
    );

    const preferredFor = (cand: FloorPoint): FloorPoint => ({ x: cand.x, y: -1.92 });
    const pair = optimizeMeetingPair({
      playerAt: { x: 0.0, y: -1.0 },
      targetAt: bartenderAt,
      targetCandidates: railStops,
      preferredFor,
      gap,
      floor,
      around: [],
      space,
      blockers,
      allowStay: true,
    });

    // Bartender moves along the bar to an open stretch (clear of regular-goat and regular-leek).
    expect(pair.moved).toBe(true);
    for (const b of blockers) expect(Math.abs(pair.target.x - b.x)).toBeGreaterThan(0.4);
    expect(pair.target.y).toBeCloseTo(-3.2, 2);
    // Sightline between Paws and bartender has zero patrons in the way.
    expect(pair.sight.blocked).toBe(0);
    expect(pair.sight.crowded).toBe(false);
    expect(talkSightline(pair.player, pair.target, blockers, gap).blocked).toBe(0);
  });

  it('pub: bartender already at an open section of the bar stays put while Paws walks up directly across', () => {
    const pub = content.rooms.pub!;
    const space = walkSpace(pub.units);
    const floor = pub.walkable.map((p) => space.to(p));
    const gap = CHAT_DISTANCE[pub.units];

    const blockers = ['regular-goat', 'regular-leek'].map((id) => {
      const h = pub.hotspots.find((x) => x.id === id)!;
      return { ...(h.target as { at: FloorPoint }).at };
    });

    // Bartender at the open right section of the bar (bar-stool-5, x = 3.24, z = -3.2).
    const bartenderAt = { x: 3.24, y: -3.2 };
    const railStops = sampleRailStops(
      [
        { x: 1.08, y: -3.2 },
        { x: 2.9, y: -3.2 },
        { x: 3.24, y: -3.2 },
      ],
      0.35,
    );

    const pair = optimizeMeetingPair({
      playerAt: { x: 2.0, y: -1.0 },
      targetAt: bartenderAt,
      targetCandidates: railStops,
      preferredFor: (cand) => ({ x: cand.x, y: -1.92 }),
      gap,
      floor,
      around: [],
      space,
      blockers,
      allowStay: true,
    });

    expect(pair.moved).toBe(false);
    expect(pair.target).toEqual(bartenderAt);
    expect(pair.sight.blocked).toBe(0);
    expect(Math.hypot(pair.player.x - pair.target.x, pair.player.y - pair.target.y)).toBeGreaterThanOrEqual(0.9 * gap);
  });

  it('pub (rules): talking to regular-badger steps clear of regular-fox sitting right in front of him', () => {
    const pub = content.rooms.pub!;
    const state = { ...newGame(content), room: 'pub', at: { x: -2.4, y: -1.2 } };
    const { state: walking } = apply(content, state, { type: 'activate', hotspot: 'regular-badger' });
    expect(walking.walk).not.toBeNull();
    const badgerAt = placedAt(state, 'pub', 'regular-badger', (pub.hotspots.find((h) => h.id === 'regular-badger')!.target as { at: FloorPoint }).at);
    const foxAt = placedAt(state, 'pub', 'regular-fox', (pub.hotspots.find((h) => h.id === 'regular-fox')!.target as { at: FloorPoint }).at);
    const sight = talkSightline(walking.walk!.target, badgerAt, [foxAt], CHAT_DISTANCE.metres);
    expect(sight.blocked).toBe(0);
    expect(Math.hypot(walking.walk!.target.x - badgerAt.x, walking.walk!.target.y - badgerAt.y)).toBeGreaterThanOrEqual(
      0.9 * CHAT_DISTANCE.metres,
    );
  });

  it('co-op (rules): talking to Cluck Berry steps clear when a queued shopper stands at her walkTo', () => {
    const coop = content.rooms['co-op']!;
    const cluck = coop.hotspots.find((h) => h.id === 'cluck-berry')!;
    const cluckAt = (cluck.target as { at: FloorPoint }).at;
    const queuedShopperAt = { ...cluck.walkTo };
    const state = { ...newGame(content), room: 'co-op', at: { x: cluck.walkTo.x, y: cluck.walkTo.y + 0.8 } };

    const { state: walking } = apply(content, state, {
      type: 'activate',
      hotspot: 'cluck-berry',
      bystanders: [queuedShopperAt],
    });
    expect(walking.walk).not.toBeNull();
    const to = walking.walk!.target;
    // Steps sideways clear of the queued shopper rather than talking through them.
    const sight = talkSightline(to, cluckAt, [queuedShopperAt], CHAT_DISTANCE.metres);
    expect(sight.blocked).toBe(0);
    expect(sight.crowded).toBe(false);
    expect(Math.hypot(to.x - cluckAt.x, to.y - cluckAt.y)).toBeGreaterThanOrEqual(0.9 * CHAT_DISTANCE.metres);
  });

  it('does not stay put in talkingDistance when a bystander stands directly between Paws and the speaker', () => {
    const floor = [
      { x: -4, y: -3 },
      { x: 4, y: -3 },
      { x: 4, y: 1 },
      { x: -4, y: 1 },
    ];
    const space = walkSpace('scene');
    const targetAt = { x: 0, y: -1.4 };
    const playerAt = { x: 0, y: 0 };
    const blocker = { x: 0, y: -0.7 };
    const res = optimizeTalkSpot({
      playerAt,
      targetAt,
      preferred: playerAt,
      gap: 1.0,
      floor,
      around: [],
      space,
      blockers: [blocker],
      allowStay: true,
    });
    // Must step sideways off x = 0 so the bystander at (0, -0.7) is not between them.
    expect(res.blocked).toBe(0);
    expect(Math.abs(res.at.x)).toBeGreaterThan(0.5);
  });

  it('pub (app/patrols): clicking the bartender while he serves bar-stool-2 walks him behind the bar to an open spot', () => {
    const pub = content.rooms.pub!;
    const state = { ...newGame(content), room: 'pub', at: { x: 0.0, y: -1.0 } };
    const session = new GameSession(content, state, { save: async () => {} });
    const renderer = new FakeRenderer();
    // Provide bar-stool world coordinates as the 3D renderer does in the live pub.
    const stoolPlaces: Record<string, FloorPoint> = {
      'bar-stool-1': { x: 1.08, y: -2.3 },
      'bar-stool-2': { x: 1.62, y: -2.3 },
      'bar-stool-3': { x: 2.16, y: -2.3 },
      'bar-stool-4': { x: 2.7, y: -2.3 },
      'bar-stool-5': { x: 3.24, y: -2.3 },
    };
    Object.assign(renderer, {
      placePoint: (place: string) => stoolPlaces[place] ?? null,
    });
    const rounds = patrols(session, renderer);
    session.locate = (hotspot) => rounds.meet(hotspot);
    session.bystanders = (except) => rounds.bystanders(except);
    rounds.shown();

    // Advance the pub simulation until the bartender walks over toward bar-stool-2 (behind regular-leek).
    let reachedBlockedSpot = false;
    for (let i = 0; i < 400; i++) {
      rounds.frame(100);
      const pos = rounds.where('bartender');
      if (pos && pos.x < 1.7) {
        reachedBlockedSpot = true;
        break;
      }
    }
    expect(reachedBlockedSpot).toBe(true);

    const beforeClick = rounds.where('bartender')!;
    // Click to talk to the bartender while he stands behind the seated patrons.
    session.dispatch({ type: 'activate', hotspot: 'bartender' });
    expect(session.state.walk?.then?.hotspot).toBe('bartender');

    // Step frames so the bartender walks behind the bar to his clear meeting spot.
    for (let i = 0; i < 60; i++) rounds.frame(100);
    const afterMeet = rounds.where('bartender')!;
    const playerTarget = session.state.walk!.target;
    const barBlockers = ['elvis-parsley', 'regular-goat', 'regular-leek'].map((id) => {
      const h = pub.hotspots.find((x) => x.id === id)!;
      return { ...(h.target as { at: FloorPoint }).at };
    });

    // Bartender moved clear of the seated bar patrons to meet Paws across an open stretch of the bar.
    expect(Math.abs(afterMeet.x - beforeClick.x)).toBeGreaterThan(0.3);
    for (const b of barBlockers) expect(Math.abs(afterMeet.x - b.x)).toBeGreaterThan(0.4);
    expect(talkSightline(playerTarget, afterMeet, barBlockers, CHAT_DISTANCE.metres).blocked).toBe(0);
  });
});
