// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameEvent, type GameState, newGame } from '../../src/domain';
import { apply, type Command } from '../../src/rules';
import { files } from './fixtures/content';

// Conversations in the room and as cutscenes (docs/CONVERSATIONS.md, "Play modes"; dialogue spec,
// "Conversations in the room and as cutscenes"): the same graph, its lines spoken over the
// speakers instead of in the panel; a choice opens the panel for that node only.

const SCENE = {
  id: 'scene',
  character: 'bartender',
  entry: 'hello',
  play: 'cutscene',
  nodes: [
    { id: 'hello', type: 'line', speaker: 'bartender', text: 'Evening, kid.', next: 'zoom' },
    { id: 'zoom', type: 'action', effects: [{ set: 'seen', to: true }], next: 'ask' },
    { id: 'ask', type: 'choice', options: [{ text: 'A job, please.', next: 'job' }] },
    { id: 'job', type: 'line', speaker: 'bartender', text: 'Grab an apron.', next: 'talk' },
    { id: 'talk', type: 'line', speaker: 'bartender', text: 'Now, tell me about yourself.', play: 'chat', next: null },
  ],
};

function given(conversation: object = SCENE, look: object = { converse: 'scene' }): Content {
  const copy = structuredClone(files);
  copy['content/conversations/scene.json'] = conversation;
  const bar = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar');
  bar.interactions.unshift({ verb: 'look', effects: [look, { say: 'Afterwards.' }] });
  return loadContent(copy);
}

/** Applies each command, ticking until the player stands still and no wait is left, unless `settle` is false. */
function play(c: Content, state: GameState, commands: readonly Command[], settle = true): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(c, state, command);
    events.push(...step.events);
    while (settle && (step.state.walk || step.state.cue)) {
      step = apply(c, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
  }
  return { state, events };
}

const inPub = (c: Content): GameState => ({ ...newGame(c), room: 'pub', at: { x: 800, y: 550 } });
const look: Command = { type: 'activate', hotspot: 'bar' };
const kinds = (events: GameEvent[]) =>
  events.flatMap((e) => (e.type === 'said' ? [`said ${e.by}: ${e.line}`] : ['chatStarted', 'chatEnded', 'choiceOffered'].includes(e.type) ? [e.type] : []));

describe('a conversation played as a cutscene', () => {
  it('says its lines over the speakers, holding each, and opens the panel only for a choice', () => {
    const c = given();
    const offered = play(c, inPub(c), [look]);
    expect(kinds(offered.events)).toEqual(['said bartender: Evening, kid.', 'chatStarted', 'choiceOffered']);
    expect(offered.state.flags['seen']).toBe(true);
    expect(offered.state.choosing).toMatchObject({ conversation: 'scene', node: 'ask', play: 'cutscene' });
    const picked = play(c, offered.state, [{ type: 'choose', option: 0 }]);
    // Back in the room after the choice, until a node switches to the panel.
    expect(kinds(picked.events)).toEqual([
      'said player: A job, please.',
      'chatEnded',
      'said bartender: Grab an apron.',
      'chatStarted',
      'said bartender: Now, tell me about yourself.',
      // What waited for the conversation runs, and the panel closes as the run of effects ends.
      'said player: Afterwards.',
      'chatEnded',
    ]);
  });

  it("holds the player's input while a line is said", () => {
    const c = given({ ...SCENE, nodes: [{ id: 'hello', type: 'line', speaker: 'bartender', text: 'Evening, kid.', next: null }] });
    const { state } = play(c, inPub(c), [look], false);
    // The walk to the bar first, then the line.
    let s = state;
    for (let i = 0; i < 200 && s.walk; i++) s = apply(c, s, { type: 'tick', dtMs: 50 }).state;
    expect(s.cue).not.toBeNull();
    expect(apply(c, s, { type: 'activate', hotspot: 'door' }).state).toBe(s);
  });
});

describe('a conversation played in the room', () => {
  it('says its lines over the speakers, and gives the room back as the last is said', () => {
    const room = { ...SCENE, play: 'room', nodes: [{ id: 'hello', type: 'line', speaker: 'bartender', text: 'Evening, kid.', next: null }] };
    const c = given(room, { converse: 'scene' });
    const walked = play(c, inPub(c), [look], false).state;
    let s = walked;
    const events: GameEvent[] = [];
    for (let i = 0; i < 200 && s.walk; i++) {
      const step = apply(c, s, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
      s = step.state;
    }
    expect(kinds(events)).toContain('said bartender: Evening, kid.');
    expect(kinds(events)).not.toContain('chatStarted');
  });

  it('plays as the converse says, over the conversation\'s own mode', () => {
    const c = given({ ...SCENE, play: 'chat' }, { converse: 'scene', play: 'cutscene' });
    const { events } = play(c, inPub(c), [look]);
    expect(kinds(events).slice(0, 2)).toEqual(['said bartender: Evening, kid.', 'chatStarted']);
    expect(events.find((e) => e.type === 'chatStarted')).toEqual({ type: 'chatStarted', character: 'bartender' });
  });

  it('plays in the panel by default, as before', () => {
    const c = given({ ...SCENE, play: undefined });
    expect(kinds(play(c, inPub(c), [look]).events).slice(0, 2)).toEqual(['chatStarted', 'said bartender: Evening, kid.']);
  });
});

describe('a conversation taking the panel', () => {
  // Requirement: Conditions. `talked` holds once the player has talked with the character, a conversation included.
  it('is a talk with its character before they have said a line', () => {
    const c = given({ ...SCENE, entry: 'ask' });
    const { state, events } = play(c, inPub(c), [look]);
    expect(kinds(events)).toEqual(['chatStarted', 'choiceOffered']);
    expect(state.met.bartender?.how).toBe('talked');
    expect(state.stamps?.talked?.bartender).toBeDefined();
  });
});

describe('play in content', () => {
  it('refuses a mode the engine has not', () => {
    const copy = structuredClone(files);
    copy['content/conversations/scene.json'] = { ...SCENE, play: 'opera', nodes: [{ ...SCENE.nodes[0], play: 'mime' }] };
    copy['content/rooms/pub.json'].hotspots[1].interactions[0].effects.push({ converse: 'scene', play: 'radio' });
    const problems = validateContent(copy).filter((i) => i.field.endsWith('play')).map((i) => `${i.file} ${i.field}`);
    expect(problems).toEqual([
      'content/conversations/scene.json nodes[0].play',
      'content/conversations/scene.json play',
      'content/rooms/pub.json hotspots[1].interactions[0].effects[1].play',
    ]);
  });
});
