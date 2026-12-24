// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { presetState, presetsOf } from '../../../src/app/presets';
import { loadContent } from '../../../src/content';
import type { GameState } from '../../../src/domain';
import { apply, type Command, type GameEvent } from '../../../src/rules';

// Each ending plays in a place of its own that no pin on the map leads back to: a blind player opened
// the map on the Bowl's stage and could never return to play (2026-12-24). The map stays behind at
// closing time, and changing worlds comes back to where the ending plays.
const content = loadContent();

function play(state: GameState, ...commands: Command[]): GameState {
  const run = (command: Command) => {
    state = apply(content, state, command).state;
  };
  for (const command of commands) {
    run(command);
    for (let i = 0; i < 4000 && (state.walk !== null || state.cue !== null || state.saying !== null); i++) run({ type: 'tick', dtMs: 200 });
  }
  return state;
}

function playWithEvents(state: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    const out = apply(content, state, command);
    state = out.state;
    events.push(...out.events);
    for (let i = 0; i < 4000 && (state.walk !== null || state.cue !== null || state.saying !== null); i++) {
      const tick = apply(content, state, { type: 'tick', dtMs: 200 });
      state = tick.state;
      events.push(...tick.events);
    }
  }
  return { state, events };
}

/** Closing time as `preset` sets it (after ringing last calls at the Act 4 party), with the map in the bag. */
function closingTime(preset: string): GameState {
  const result = presetState(content, presetsOf(content).find((p) => p.id === preset)!);
  if ('problem' in result) throw new Error(result.problem);
  const { state } = result;
  const carried = [...new Set([...state.inventory.carried, 'map', 'empty-glass'])];
  return play(
    { ...state, inventory: { ...state.inventory, carried }, flags: { ...state.flags, 'crows-marked': true, 'online-open': true, 'dream-open': true } },
    { type: 'begin', ...result.begin },
    { type: 'activate', hotspot: 'bell' },
    { type: 'leave' },
  );
}

/** The ending `preset` leads to, just begun, by way of closing time. */
function ending(preset: string): GameState {
  return play(closingTime(preset), { type: 'activate', hotspot: 'bartender' }, { type: 'trigger', character: 'bartender', trigger: 'said-goodnight' }, { type: 'leave' });
}

describe('The endings of Act 4', () => {
  it('stays in the closed pub till goodnight', () => {
    const night = closingTime('act4-band');
    expect([night.act, night.room, night.talking]).toEqual(['4', 'pub-closed', undefined]);
    expect(play(night, { type: 'useItem', item: 'map' }).room).toBe('pub-closed');
    expect(play(night, { type: 'enterWorld', world: 'online' }).room).toBe('pub-closed');
    expect(play(night, { type: 'enterWorld', world: 'dream' }).room).toBe('pub-closed');
  });

  it.each(['studio', 'star', 'online', 'songwriter', 'band'])('keeps the player where the %s ending plays', (id) => {
    const start = ending(`act4-${id}`);
    expect(start.act).toBe(`4-${id}`);
    expect(start.inventory.carried).not.toContain('map');
    const room = start.room;
    expect(play(start, { type: 'useItem', item: 'map' }).room).toBe(room);

    const world = content.rooms[room]!.world;
    for (const other of content.worlds.filter((w) => w.id !== world)) {
      const back = play(start, { type: 'enterWorld', world: other.id }, { type: 'enterWorld', world });
      expect(back.room, `back from ${other.id}`).toBe(room);
    }
  });

  it('places Mr P. Ano on stage and returning friends in the stadium VIP area in 4-band', () => {
    const backstage = content.rooms['backstage']!;
    const stadium = content.rooms['stadium']!;
    expect(backstage.hotspots.some((h) => 'entity' in h.target && h.target.entity === 'shop-owner')).toBe(true);
    expect(stadium.hotspots.some((h) => h.id === 'stage-shop-owner' && 'entity' in h.target && h.target.entity === 'shop-owner')).toBe(true);
    const vipIds = stadium.hotspots.filter((h) => h.id.startsWith('vip-')).map((h) => ('entity' in h.target ? h.target.entity : ''));
    expect(vipIds).toEqual(expect.arrayContaining(['bartender', 'song-master', 'starchy', 'husk', 'cop', 'sheryl-caw']));
  });

  it('has the VIP guests turned to the stage, and the band start once the cat is up there', () => {
    const stadium = content.rooms['stadium']!;
    for (const h of stadium.hotspots.filter((h) => h.id.startsWith('vip-'))) {
      const { target } = h;
      if (!('entity' in target) || !target.faces || target.faces === 'camera') throw new Error(`${h.id} looks at the camera`);
      expect(target.faces, h.id).toEqual({ x: 0, y: -2.8 });
    }
    const shows = stadium.hotspots.find((h) => h.id === 'stage')!.interactions.filter((i) => i.effects.some((e) => 'hold' in e));
    expect(shows).toHaveLength(3);
    for (const { effects } of shows) expect(effects.findIndex((e) => 'move' in e)).toBeLessThan(effects.findIndex((e) => 'hold' in e));
  });

  it('lets Paws chat with the band in photo-booth-later in 4-online', () => {
    const booth = content.rooms['photo-booth-later']!;
    const talkable = booth.hotspots
      .filter((h) => h.interactions.some((i) => i.effects.some((e) => 'talk' in e)))
      .map((h) => ('entity' in h.target ? h.target.entity : ''));
    expect(talkable).toEqual(expect.arrayContaining(['hare-styles', 'jimi-hendricks', 'bob-marrow', 'mariah-carrot']));
  });

  it('has side characters on high-street-later that Paws reminisces about without chatting', () => {
    const street = content.rooms['high-street-later']!;
    const sidePeople = street.hotspots.filter((h) => h.id.startsWith('reminisce-'));
    expect(sidePeople.length).toBeGreaterThanOrEqual(5);
    for (const person of sidePeople) {
      expect(person.interactions.some((i) => i.effects.some((e) => 'talk' in e || 'converse' in e))).toBe(false);
    }
  });

  it('plays flashbacks during Pidge Hilton interview in 4-star and when remembering/writing in 4-home', () => {
    const star = ending('act4-star');
    const interviewed = play(star, { type: 'activate', hotspot: 'door' });
    expect(interviewed.talking).toBe('pidge-hilton');
    const flashed = playWithEvents(interviewed, { type: 'trigger', character: 'pidge-hilton', trigger: 'flashback-arrival' });
    const roomsVisited = flashed.events.flatMap((e) => (e.type === 'roomChanged' ? [e.room] : []));
    expect(roomsVisited).toEqual(['coach-station', 'star-flat']);
    expect(flashed.state.talking).toBe('pidge-hilton');

    const studio = ending('act4-studio');
    const home = play(
      studio,
      { type: 'useItem', item: 'pike-contract' },
      { type: 'useItem', item: 'torn-contract' },
      { type: 'activate', hotspot: 'colonel' },
    );
    expect(home.act).toBe('4-home');
    expect(home.room).toBe('literal-village-later');
    const homeFlash = playWithEvents(home, { type: 'activate', hotspot: 'bed' });
    const homeRooms = homeFlash.events.flatMap((e) => (e.type === 'roomChanged' ? [e.room] : []));
    expect(homeRooms).toEqual(['coach-station', 'pub-closed', 'literal-village-later']);
    expect(homeFlash.state.goals).toContain('home-done');
  });
});
