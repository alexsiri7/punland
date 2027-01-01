// The security chick at the Co-op's door is talked to like anyone else, hiccups or not (Alex 2027-01-01).
import { describe, expect, it } from 'vitest';
import type { GameState } from '../../../src/domain';
import { newGame } from '../../../src/domain';
import { apply } from '../../../src/rules';
import { loadContent } from '../../../src/content';
import { chooseNext, commandOf, nextsNow, type Step } from '../support/chat';

const content = loadContent();
const base = newGame(content);
const hiccups: GameState = {
  ...base,
  act: '1',
  room: 'co-op',
  at: { ...content.rooms['co-op']!.start },
  flags: { ...base.flags, 'chef-briefed': true },
};

/** Plays `step` offline, until the chat waits for a reply or is over. */
function play(state: GameState, step: Step) {
  let result = apply(content, state, commandOf(step, state), { offline: true });
  const events = [...result.events];
  for (let i = 0; i < 400 && !result.state.choosing && (result.state.walk || result.state.cue || i < 2); i += 1) {
    result = apply(content, result.state, { type: 'tick', dtMs: 500 }, { offline: true });
    events.push(...result.events);
  }
  return { state: result.state, said: events.flatMap((e) => (e.type === 'said' ? [e.line] : [])) };
}

describe('the security chick by the Co-op door', () => {
  it('opens a chat on what the cat can say while she has the hiccups, with no scripted line first', () => {
    const { state, said } = play(hiccups, { type: 'activate', hotspot: 'eggy-pop' });
    expect(state.choosing?.conversation).toBe('eggy-pop-offline');
    expect(said).toEqual([]);
    expect(nextsNow(content, state)).toContain('hiccups-since-breakfast');
  });

  it('opens her AI chat too', () => {
    let result = apply(content, hiccups, { type: 'activate', hotspot: 'eggy-pop' });
    for (let i = 0; i < 100 && !result.state.talking; i += 1) result = apply(content, result.state, { type: 'tick', dtMs: 500 });
    expect(JSON.stringify(result.state.talking)).toContain('eggy-pop');
  });

  it.each(['hiccups-since-breakfast', 'hiccups-egg-due'])('tells the cat why there are no eggs (%s)', (target) => {
    const { state } = play(play(hiccups, { type: 'activate', hotspot: 'eggy-pop' }).state, chooseNext(content, target));
    expect(state.known).toContain('eggy-hiccups');
    const back = play(state, chooseNext(content, 'hiccups-tried-water')).state;
    expect(nextsNow(content, back)).toContain('hiccups-egg-not-yet');
    expect(nextsNow(content, back)).not.toContain('hiccups-egg-due');
    expect(nextsNow(content, back)).not.toContain('hiccups-fright-cure');
  });
});
