// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { presetState, presetsOf } from '../../../src/app/presets';
import { loadContent } from '../../../src/content';
import type { CharacterId, Condition, GameState } from '../../../src/domain';
import { allHold, apply, type Command, type GameEvent, offers, triggerOf } from '../../../src/rules';
import { having, hotspotIn, linesOf } from './files';

// Alex, 2026-12-22: the bartender only gives the band page. The next morning, over the cookie bridge,
// Billy Gruff is at The Bird Place: he admires the phone (he lost one just like it), says how to make
// the page, and once it is made gives the rest of the Act 2 goals.
const content = loadContent();
const REST = ['write-song', 'big-image', 'recruit-one', 'sate-influencers', 'top-charts'];
const BILLY = 'pub-regular-goat';

function play(state: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  const run = (command: Command) => {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  };
  for (const command of commands) {
    run(command);
    for (let i = 0; i < 2000 && (state.walk !== null || state.cue !== null || state.saying !== null); i++) run({ type: 'tick', dtMs: 200 });
  }
  return { state, events };
}
const lines = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
const shown = (state: GameState, goal: string) => allHold(content, state, [{ shown: goal } as unknown as Condition]);
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const fire = (character: string, trigger: string): Command => ({ type: 'trigger', character: character as CharacterId, trigger });
const says = (state: GameState, character: string) =>
  offers(content, state, character).flatMap((o) => (o.kind === 'say' ? [o.trigger] : []));

function preset(id: string): GameState {
  const result = presetState(content, presetsOf(content).find((p) => p.id === id)!);
  if ('problem' in result) throw new Error(result.problem);
  return play(result.state, { type: 'begin', ...result.begin }).state;
}

/** The morning after, at The Bird Place, the chat with Billy just opened. */
function met(): { state: GameState; events: GameEvent[] } {
  const start = preset('act2-billy');
  return play({ ...start, room: 'cookie-bridge', at: { ...content.rooms['cookie-bridge']!.start }, flags: { ...start.flags, 'cookies-accepted': true } }, activate('gate'));
}

describe('Billy Gruff guides Act 2', () => {
  it('pockets the phone meaning to find its owner', () => {
    const box = hotspotIn(content, 'pub', 'lost-and-found');
    const finds = box.interactions.filter((i) => i.effects.some((e) => 'give' in e && e.give === 'found-phone'));
    expect(finds).toHaveLength(2);
    // Both ways of finding it say the same: he sees it, and means to give it back.
    const upTo = (i: (typeof finds)[number]) => linesOf(i.effects.slice(0, i.effects.findIndex((e) => 'give' in e && e.give === 'found-phone')));
    expect(upTo(finds[1]!)).toHaveLength(3);
    expect(upTo(finds[0]!)).toEqual(upTo(finds[1]!));
  });

  it.each(['prime-slot-plan', 'answer-prime-slot-ideas'])('gets only the band page from the bartender (%s)', (trigger) => {
    const start = preset('act2');
    const night: GameState = { ...start, room: 'pub', at: { ...content.rooms.pub!.start }, cue: null, goals: [...start.goals, 'help-close'], addedGoals: [...(start.addedGoals ?? []), 'prime-slot'], talking: 'bartender' as CharacterId };
    expect(triggerOf(content, night, 'bartender' as CharacterId, trigger)).toBeDefined();
    const { state } = play(night, fire('bartender', trigger), { type: 'leave' });
    expect(shown(state, 'make-page')).toBe(true);
    for (const goal of REST) expect(shown(state, goal), goal).toBe(false);
    expect(state.day).toBeGreaterThanOrEqual(1);
  });

  it('meets Billy at The Bird Place, once, and learns how to make the page', () => {
    const { state, events } = met();
    expect(state.room).toBe('feed');
    const meeting = content.rooms.feed!.onStart![0]!;
    const phone = linesOf(meeting.effects.find((e) => 'say' in e && e.by === BILLY))[0]!;
    expect(lines(events)).toContain(phone);
    expect(state.talking).toBe(BILLY);
    expect(says(state, BILLY)).toContain('answer-bird-place-plot');
    expect(says(state, BILLY)).not.toContain('billy-plan');
    const left = play(state, { type: 'leave' }).state;
    expect(left.talking).toBeFalsy();
    expect(lines(play({ ...left, room: 'phone-map' }, activate('bird-place')).events)).not.toContain(phone);
  });

  it('gets the rest of the goals from Billy once the page is made', () => {
    const page = play(met().state, { type: 'leave' }, activate('create-page'), { type: 'setBandName', name: 'The Strays' }).state;
    expect(page.goals).toContain('make-page');
    expect(page.talking).toBe(BILLY);
    for (const goal of REST) expect(shown(page, goal), goal).toBe(false);
    expect(says(page, BILLY)).toContain('billy-plan');
    const { state } = play(page, fire(BILLY, 'billy-plan'), { type: 'leave' });
    for (const goal of REST) expect(shown(state, goal), goal).toBe(true);
    // From then on he is the fan who reposts the band.
    expect(play(state, activate('superfan')).state.flags['online-tagged-billy']).toBe(true);
  });

  it('can still ask Billy after walking away from him, there or at the pub', () => {
    const away = play(met().state, { type: 'leave' }, activate('create-page'), { type: 'setBandName', name: 'The Strays' }, { type: 'leave' }).state;
    expect(play(away, activate('superfan')).state.talking).toBe(BILLY);
    // At the pub, Billy hands over his chewed clipping directly (no chat needed), revealing the Act 2 goals.
    const pub = play({ ...away, room: 'pub', at: { ...content.rooms.pub!.start } }, activate('regular-goat'));
    expect(pub.state.flags['billy-article-given']).toBe(true);
    expect(pub.state.inventory.carried).toContain('billy-article');
    expect(pub.state.article).toBeDefined();
    for (const goal of REST) expect(shown(pub.state, goal), goal).toBe(true);
  });

  it('hears nothing about the rest from the bartender before Billy has told him', () => {
    const away = play(met().state, { type: 'leave' }).state;
    const visit = play({ ...away, room: 'pub', at: { ...content.rooms.pub!.start } }, { type: 'begin' }, activate('bartender'));
    // She only asks after the page: nothing of the band, its name or a new song.
    const { interactions } = hotspotIn(content, 'pub', 'bartender');
    expect(lines(visit.events)).toEqual(linesOf(having(interactions, { talk: 'bartender' }, { not: { goal: 'make-page' } })));
    expect(says(visit.state, 'bartender')).not.toContain('answer-climb-lead');
  });

  it("gives the prime slot at Number One even with nothing else on Billy's list done, and lets the Song Master hear of it", () => {
    // A blind playthrough (2026-12-24), its rehearsal tape not made, was sent to tell him, with his door locked and the days stopped.
    const start = preset('act2');
    const goals = [...start.goals, 'help-close', 'top-charts', 'make-page'];
    const booked: GameState = {
      ...start,
      room: 'pub',
      at: { ...content.rooms.pub!.start },
      cue: null,
      goals: [...new Set(goals)],
      addedGoals: [...new Set([...(start.addedGoals ?? []), 'prime-slot', ...REST])],
      flags: { ...start.flags, 'song-lesson': true, 'prime-slot-booked': false },
      band: [{ character: 'bob-marrow' as CharacterId, instrument: 'hand-drums' as never }],
      stats: { ...start.stats, 'music-quality': 5000 },
      talking: 'bartender' as CharacterId,
    };
    const asked = play(booked, fire('bartender', 'booked-prime-slot'), { type: 'leave' }).state;
    expect(asked.flags['prime-slot-booked']).toBe(true);
    const { state, events } = play({ ...asked, room: 'high-street', at: { ...content.rooms['high-street']!.start } }, activate('flat-door'));
    expect(state.goals).toContain('prime-slot');
    expect(shown(state, 'see-song-master')).toBe(true);
    expect(events).toContainEqual(expect.objectContaining({ type: 'roomChanged', room: 'flat' }));
  });
});
