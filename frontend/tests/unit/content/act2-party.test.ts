// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { presetState, presetsOf } from '../../../src/app/presets';
import { loadContent } from '../../../src/content';
import chatsData from '../../../src/content/chats.json';
import { chatStages, type GameState, type WrittenChats } from '../../../src/domain';
import { apply, type Command, type GameEvent } from '../../../src/rules';

// The victory party moved from the end of Act 1 to the end of Act 3 (start of Act 4):
// chat with everyone who helped along the way (each leaves through the door after talking),
// or ring the last-call bell on the bar to send everyone out saying "Byee!" and leave Nina & Paws alone.
const content = loadContent();
const party = content.rooms['pub-party']!;

function play(state: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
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

function startAct4Party(): GameState {
  const preset = presetsOf(content).find((p) => p.id === 'act4-band')!;
  const result = presetState(content, preset);
  if ('problem' in result) throw new Error(result.problem);
  return play(result.state, { type: 'begin', ...result.begin }).state;
}

describe('the victory party at the start of Act 4', () => {
  it('moved out of Act 2 start (which goes straight to closing up in the pub)', () => {
    const act2Effects = content.acts.find((a) => a.id === '2')!.onStart!;
    expect(act2Effects.at(-1)).toEqual({ goTo: 'pub' });
    const act4 = content.acts.find((a) => a.id === '4')!;
    expect(act4.start?.room).toBe('pub-party');
  });

  it('has the helping cast dancing to Murder on the Dance Floor with a last-call bell', () => {
    expect(party.music).toBe('music/murder-on-the-dance-floor');
    const entities = party.hotspots.flatMap((h) => ('entity' in h.target ? [h.target.entity] : []));
    expect(entities).toEqual(
      expect.arrayContaining([
        'sheryl-caw',
        'second-crow',
        'third-crow',
        'song-master',
        'shop-owner',
        'cop',
        'starchy',
        'husk',
        'hare-styles',
        'baa-no',
        'bartender',
      ]),
    );
    expect(party.hotspots.some((h) => h.id === 'bell' && 'node' in h.target && h.target.node === 'bell')).toBe(true);
  });

  it('lets Paws chat with guests who then leave one by one through the door', () => {
    const atParty = startAct4Party();
    expect(atParty.room).toBe('pub-party');
    const talked = play(atParty, { type: 'activate', hotspot: 'starchy' });
    expect(talked.state.talking).toBe('starchy');
    const afterLeave = play(talked.state, { type: 'leave' });
    expect(afterLeave.state.flags['party-left-starchy']).toBe(true);
    expect(afterLeave.events.some((e) => e.type === 'wentThrough' && e.who === 'starchy' && e.way === 'out')).toBe(true);
  });

  it('rings the last-call bell so everyone says Byee! and leaves Nina and Paws in pub-closed', () => {
    const atParty = startAct4Party();
    const rung = play(atParty, { type: 'activate', hotspot: 'bell' });
    expect(rung.events.some((e) => e.type === 'said' && e.line === 'Byee!')).toBe(true);
    expect(rung.events.some((e) => e.type === 'wentThrough' && e.way === 'out')).toBe(true);
    expect(rung.state.room).toBe('pub-closed');
    expect(rung.state.flags['party-over']).toBe(true);
  });

  it('serves bespoke Act 4 written chats and AI briefs (not Act 1/2 chats) for every party guest', () => {
    const atParty = startAct4Party();
    const written = chatsData as unknown as WrittenChats;
    const guests = [
      'sheryl-caw',
      'second-crow',
      'third-crow',
      'song-master',
      'shop-owner',
      'cop',
      'starchy',
      'husk',
      'hare-styles',
      'baa-no',
    ] as const;
    for (const cid of guests) {
      const stages = chatStages(written, content, atParty, cid);
      expect(stages[0]?.id, `${cid} top written chat stage in Act 4 party`).toBe('act4-party');
      expect(stages[0]?.topics.length, `${cid} act4-party topics`).toBeGreaterThanOrEqual(4);
    }
  });
});
