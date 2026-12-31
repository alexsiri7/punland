// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { doomScrollSpeed, inboxUnreadCount, sceneView, studioFilterOf } from '../../../src/app/game';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { easedMs, type GameState, meetingPoint, newGame, WALK_PACE, worldMapOf } from '../../../src/domain';
import { apply, type Command, type GameEvent, isPresent } from '../../../src/rules';

const content = loadContent();
const tick = (dtMs = 100): Command => ({ type: 'tick', dtMs });

function play(state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  let step = apply(content, state, command);
  const events = [...step.events];
  for (
    let i = 0;
    i < 2000 && (step.state.walk !== null || step.state.cue !== null || step.state.saying !== null);
    i++
  ) {
    step = apply(content, step.state, tick(200));
    events.push(...step.events);
  }
  return { state: step.state, events };
}

function act2Online(room: string, more: Partial<GameState> = {}): GameState {
  return {
    ...newGame(content),
    act: '2',
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
    room,
    at: content.rooms[room]!.start ?? newGame(content).at,
    visited: ['coach-station', room],
    ...more,
  };
}

describe('Online World Redesign', () => {
  it('starts Online on phone-map and wires world.map to phone-map', () => {
    const online = content.worlds.find((w) => w.id === 'online');
    expect(online?.start).toBe('phone-map');
    expect(online?.map).toBe('phone-map');
  });

  it('keeps Inbox hidden on phone-map in Act 2 and reveals it in Act 3', () => {
    const phone = content.rooms['phone-map']!;
    const inboxHotspot = phone.hotspots.find((h) => h.id === 'inbox')!;
    expect(isPresent(content, act2Online('phone-map'), inboxHotspot)).toBe(false);
    expect(isPresent(content, act2Online('phone-map', { act: '3' }), inboxHotspot)).toBe(true);
  });

  // Alex's dev-site report, 2026-12-27: nothing but The Bird Place until the other apps make sense.
  it('shows Greenroom Park once a band is wanted and Band Stage once someone has joined it', () => {
    const tiles = (state: GameState) =>
      content.rooms['phone-map']!.hotspots.filter((h) => isPresent(content, state, h)).map((h) => h.id);
    const wanted = ['prime-slot', 'make-page', 'recruit-one'];
    const firstMorning = act2Online('phone-map', {
      flags: { 'online-open': true },
      goals: ['help-close'],
      addedGoals: ['prime-slot', 'make-page'],
    });
    expect(tiles(firstMorning)).toEqual(['bird-place', 'close']);

    // Billy hands his clipping, and its goals, over in the pub too, and the golden egg brings a whole
    // band: until The Bird Place has been entered, still nothing else.
    const early = {
      ...firstMorning,
      addedGoals: wanted,
      goals: ['help-close', 'recruit-one'],
      band: [{ character: 'elvis-parsley', instrument: 'vocals' }],
    };
    expect(tiles(early)).toEqual(['bird-place', 'close']);
    expect(tiles({ ...early, visited: [...early.visited, 'feed'] })).toEqual([
      'bird-place',
      'greenroom',
      'band-stage',
      'close',
    ]);

    const pageMade = act2Online('phone-map', { goals: ['help-close', 'make-page'], addedGoals: ['prime-slot'] });
    expect(tiles(pageMade)).not.toContain('greenroom');
    const bandWanted = { ...pageMade, addedGoals: wanted };
    expect(tiles(bandWanted)).toContain('greenroom');
    expect(tiles(bandWanted)).not.toContain('band-stage');

    // Elvis joins: both apps stay, also if he leaves again and in Act 3.
    const park = {
      ...bandWanted,
      room: 'greenroom',
      bandName: 'The Whiskers',
      stats: { ...newGame(content).stats, 'music-quality': 420 },
    };
    const joined = play(park, { type: 'recruit', character: 'elvis-parsley', deal: 'join', choice: 'vocals' }).state;
    expect(joined.flags['band-started']).toBe(true);
    expect(tiles(joined)).toEqual(expect.arrayContaining(['greenroom', 'band-stage']));
    expect(tiles({ ...joined, band: [] })).toEqual(expect.arrayContaining(['greenroom', 'band-stage']));
    // The prime slot, which ends Act 2, has reached every goal on Billy's list.
    const act3 = { ...joined, act: '3', goals: [], pastGoals: [...joined.goals, 'recruit-one'], addedGoals: [], band: [] };
    expect(tiles(act3)).toEqual(expect.arrayContaining(['greenroom', 'band-stage']));
  });

  it('toggles phone-map via openWorldMap from online rooms', () => {
    const start = act2Online('trending');
    const opened = play(start, { type: 'openWorldMap' }).state;
    expect(opened.room).toBe('phone-map');
    const closed = play(opened, { type: 'openWorldMap' }).state;
    expect(closed.room).toBe('trending');
  });

  it('puts the phone away from its own screen, even when it was opened from a room Online', () => {
    const opened = play(act2Online('trending'), { type: 'openWorldMap' }).state;
    const away = content.rooms['phone-map']!.hotspots.find((h) =>
      h.interactions.some((i) => i.effects.some((e) => 'goBack' in e)),
    )!;
    const { state } = play(opened, { type: 'activate', hotspot: away.id });
    expect(content.rooms[state.room]!.world).toBe('street');
  });

  it('blocks leaving cookie-bridge and escalates Reject endlessly in chat until Accept drops deadpan browser-cookie', () => {
    const first = {
      ...newGame(content),
      act: '2',
      flags: { 'online-open': true },
      room: 'phone-map',
      at: content.rooms['phone-map']!.start!,
      visited: ['coach-station', 'phone-map'],
    };
    let s = play(first, { type: 'activate', hotspot: 'bird-place' }).state;
    expect(s.room).toBe('cookie-bridge');
    expect(s.chat).toBe('cookie-badger');
    expect(s.prompting).toBeUndefined();
    expect(s.choosing?.node).toBe('accept-or-reject-all');

    // Reject 5 times in a row in the chat drawer: escalates and NEVER lets the player leave
    for (let i = 0; i < 5; i++) {
      s = play(s, { type: 'choose', option: 1 }).state;
      expect(s.room).toBe('cookie-bridge');
      expect(s.chat).toBe('cookie-badger');
      expect(s.prompting).toBeUndefined();
      expect(s.choosing).toBeDefined();
      expect(s.flags['cookies-accepted']).not.toBe(true);
    }

    // Accepting gives deadpan browser-cookie and crosses into The Bird Place (feed) with unclaimed plot
    const arrived = play(s, { type: 'choose', option: 0 }).state;
    // Billy Gruff is there, and the chat with him opens (Alex, 2026-12-22).
    expect(arrived.talking).toBe('pub-regular-goat');
    const accepted = play(arrived, { type: 'leave' }).state;
    expect(accepted.flags['cookies-accepted']).toBe(true);
    expect(accepted.inventory.carried).toContain('browser-cookie');
    expect(accepted.room).toBe('feed');
    expect(accepted.flags['page-made']).not.toBe(true);

    const feedRoom = content.rooms['feed']!;
    const createPlot = feedRoom.hotspots.find((h) => h.id === 'create-page')!;
    const bandPage = feedRoom.hotspots.find((h) => h.id === 'page')!;
    const likes = feedRoom.hotspots.find((h) => h.id === 'likes')!;
    expect(isPresent(content, accepted, createPlot)).toBe(true);
    expect(isPresent(content, accepted, bandPage)).toBe(false);
    expect(isPresent(content, accepted, likes)).toBe(false);

    // Claiming the plot creates the band page and swaps the empty plot for the finished Band Page
    const claimed = play(accepted, { type: 'activate', hotspot: 'create-page' }).state;
    const building = play(claimed, { type: 'setBandName', name: 'The Strays' }).state;
    expect(building.talking).toBe('pub-regular-goat');
    const built = play(building, { type: 'leave' }).state;
    expect(built.flags['page-made']).toBe(true);
    expect(built.goals).toContain('make-page');
    expect(isPresent(content, built, createPlot)).toBe(false);
    expect(isPresent(content, built, bandPage)).toBe(true);
    expect(isPresent(content, built, likes)).toBe(true);

    // Clicking the Moon in the sky transforms it to the Sun (Day Mode), and clicking the Sun brings back Night!
    const moon = feedRoom.hotspots.find((h) => h.id === 'moon')!;
    const sun = feedRoom.hotspots.find((h) => h.id === 'sun')!;
    expect(isPresent(content, built, moon)).toBe(true);
    expect(isPresent(content, built, sun)).toBe(false);
    const day = play(built, { type: 'activate', hotspot: 'moon' }).state;
    expect(day.flags['bird-day-mode']).toBe(true);
    expect(isPresent(content, day, moon)).toBe(false);
    expect(isPresent(content, day, sun)).toBe(true);
    const night = play(day, { type: 'activate', hotspot: 'sun' }).state;
    expect(night.flags['bird-day-mode']).toBe(false);
    expect(isPresent(content, night, moon)).toBe(true);
    expect(isPresent(content, night, sun)).toBe(false);
  });

  it('locks Paws on the Doomscroll timeline in Act 3 until find-out, accelerating as clues pile up', () => {
    const t0 = act2Online('timeline', { act: '3', goals: [] });
    const blocked = play(t0, { type: 'openWorldMap' });
    expect(blocked.state.room).toBe('timeline');
    expect(blocked.events).toContainEqual(expect.objectContaining({ type: 'said', line: 'I should read some more.' }));

    const s0 = doomScrollSpeed(t0);
    const s3 = doomScrollSpeed({
      ...t0,
      flags: { ...t0.flags, 'news-missing': true, 'news-row': true, 'news-wanted': true },
    });
    expect(s3).toBeGreaterThan(s0);
    expect(s3).toBeGreaterThanOrEqual(1.5);

    const unlocked = play({ ...t0, goals: ['find-out'] }, { type: 'openWorldMap' }).state;
    expect(unlocked.room).toBe('phone-map');
  });

  it('tracks live 42 UNREAD in Act 3 inbox and clears to 0 once read', () => {
    const inbox = act2Online('inbox', {
      act: '3',
      flags: { 'online-open': true, 'cookies-accepted': true, 'band-quit-msgs': true },
    });
    expect(inboxUnreadCount(inbox)).toBe(42);
    const after = play(inbox, { type: 'activate', hotspot: 'unread' }).state;
    expect(after.flags['band-quit-read']).toBe(true);
    expect(inboxUnreadCount(after)).toBe(0);
  });

  it("gives the phone's Inbox badge the inbox's own unread count", () => {
    const flags = { 'online-open': true, 'cookies-accepted': true, 'band-quit-msgs': true };
    const badge = (more: Record<string, boolean>) =>
      sceneView(new GameSession(content, act2Online('phone-map', { act: '3', flags: { ...flags, ...more } }), { save: async () => {} })).unreadCount;
    expect(badge({})).toBe(42);
    expect(badge({ 'band-quit-read': true })).toBe(0);
  });

  it('applies live screen filters in Photo Studio and clears them outside', () => {
    const studio = act2Online('photo-booth');
    expect(studioFilterOf(studio)).toBe('');
    const prompted = play(studio, { type: 'activate', hotspot: 'filters' }).state;
    expect(prompted.prompting?.options.length).toBe(5);
    const coffee = play(prompted, { type: 'answer', option: 3 }).state;
    expect(studioFilterOf(coffee)).toBe('coffee');
    expect(studioFilterOf({ ...coffee, room: 'feed' })).toBe('');
  });

  it('walks right next to a scrolling Doomscroll station when given its live near spot', () => {
    const feed = act2Online('timeline');
    // Thread's static walkTo is x = -2.5, but if it is currently passing at x = 1.9 on the belt,
    // activating it with `near` sends Paws to x = 1.9 right beside it instead of x = -2.5.
    const stepped = apply(content, feed, {
      type: 'activate',
      hotspot: 'thread',
      near: { x: 1.9, y: -0.52 },
    });
    expect(stepped.state.walk).not.toBeNull();
    expect(stepped.state.walk!.target.x).toBeCloseTo(1.9, 1);
    expect(stepped.state.walk!.target.y).toBeCloseTo(-0.52, 1);

    // A live position past the right edge of the walkable belt clamps cleanly inside the walkway.
    const clamped = apply(content, feed, {
      type: 'activate',
      hotspot: 'suggested',
      near: { x: 4.1, y: -0.52 },
    });
    expect(clamped.state.walk).not.toBeNull();
    expect(clamped.state.walk!.target.x).toBeLessThanOrEqual(3.16);
    expect(clamped.state.walk!.target.x).toBeGreaterThan(2.8);
  });

  it('meets a station the belt carries on, from either side of it', () => {
    const belt = { x: -0.56, y: 0 };
    for (const x of [2.5, -0.5]) {
      const from = { x: 0.9, y: -0.45 };
      const met = meetingPoint({ x, y: -0.52 }, belt, from, WALK_PACE);
      // Further along the belt than it was, and there just as Paws gets there.
      expect(met.x).toBeLessThan(x);
      const walkMs = easedMs(Math.hypot(met.x - from.x, met.y - from.y), WALK_PACE);
      const beltMs = ((x - met.x) / 0.56) * 1000;
      expect(Math.abs(beltMs - walkMs)).toBeLessThan(100);
    }
  });

  it('falls back to phone-map as Online world map when Annie omits world.map', () => {
    const annieLike = {
      ...content,
      worlds: content.worlds.map((w) => {
        if (w.id !== 'online') return w;
        const { map: _omitted, ...rest } = w;
        return rest;
      }),
    };
    const online = annieLike.worlds.find((w) => w.id === 'online')!;
    expect(worldMapOf(annieLike, online)).toBe('phone-map');
    const step = apply(annieLike, act2Online('trending'), { type: 'openWorldMap' });
    expect(step.state.room).toBe('phone-map');
  });
});
