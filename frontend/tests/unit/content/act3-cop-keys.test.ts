// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../../src/domain';
import { apply, offers } from '../../../src/rules';

const content = loadContent();

function play(state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, command);
    events.push(...step.events);
    let guard = 0;
    while ((step.state.walk || step.state.cue) && guard < 4000) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
      events.push(...step.events);
      guard++;
    }
    state = step.state;
  }
  return { state, events };
}

/** Act 3 at the coach station, glasses on, the Song Master's door tried: the keys are on the cop's belt. */
function atStation(): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '3',
    room: 'coach-station',
    at: { ...content.rooms['coach-station']!.start },
    goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station'],
    addedGoals: ['clear-name', 'find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys'],
    flags: {
      ...base.flags,
      'went-home': true,
      'back-in-punland': true,
      'back-lines-done': true,
      'keys-briefed': true,
      'tried-sm-door': true,
    },
    inventory: { carried: ['incognito-glasses'], pickedUp: ['incognito-glasses'] },
    worn: ['incognito-glasses'],
  };
}

describe('Act 3: getting the keys from the beet cop', () => {
  it('clicking the cop opens a chat with him instead of a look line', () => {
    const { events } = play(atStation(), [{ type: 'activate', hotspot: 'cop' }]);
    expect(events).toContainEqual({ type: 'conversationStarted', character: 'cop' });
  });

  it('getting him talking, then the photo, gives the keys', () => {
    let { state } = play(atStation(), [{ type: 'activate', hotspot: 'cop' }]);
    ({ state } = play(state, [{ type: 'trigger', character: 'cop', trigger: 'cop-opened-up' }]));
    expect(state.flags['cop-chatty']).toBe(true);
    const shot = play(state, [{ type: 'trigger', character: 'cop', trigger: 'cop-photo' }]);
    ({ state } = shot);
    // Starchy's snap comes out first, Husk caught in it with the keys, and then they are the player's.
    expect(shot.events.filter((e) => e.type === 'itemAdded').map((e) => e.item)).toEqual(['photo-cop', 'cop-keys']);
    // Chat stays open (same close-up camera) while Starchy moves in and Husk grabs the keys, closing only at the end.
    const starchyMove = shot.events.findIndex((e) => e.type === 'entityMoved' && e.hotspot === 'starchy-with-me');
    const huskMove = shot.events.findIndex((e) => e.type === 'entityMoved' && e.hotspot === 'husk-with-me');
    const closed = shot.events.findIndex((e) => e.type === 'chatClosed');
    expect(starchyMove).toBeGreaterThanOrEqual(0);
    expect(huskMove).toBeGreaterThan(starchyMove);
    expect(closed).toBeGreaterThan(huskMove);
    expect(state.inventory.carried).toContain('cop-keys');
    expect(state.goals).toContain('get-keys');
  });

  it('offers the photo in the cat\'s own words, never "Ask for: the beet cop\'s keys"', () => {
    // Picking "Ask for: <keys>" played the photo shoot as the cop's answer to being asked for his keys.
    let { state } = play(atStation(), [{ type: 'activate', hotspot: 'cop' }]);
    ({ state } = play(state, [{ type: 'trigger', character: 'cop', trigger: 'cop-opened-up' }]));
    const offered = offers(content, state, 'cop');
    expect(offered.some((o) => o.kind === 'ask')).toBe(false);
    expect(offered).toContainEqual({ kind: 'say', trigger: 'cop-photo', text: content.characters.cop!.triggers!.find((t) => t.id === 'cop-photo')!.ask });
  });
});
