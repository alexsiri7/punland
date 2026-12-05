// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameEvent, type GameState, newGame } from '../../src/domain';
import { apply, type Command } from '../../src/rules';
import { files } from './fixtures/content';

// Conversations as graphs (docs/CONVERSATIONS.md, dialogue spec "Conversations as graphs"):
// a conversation is lines, choices, actions, branches and an improv turn, played in the
// conversation panel with its character, from a `converse` effect.

const INTRO = {
  id: 'intro',
  character: 'bartender',
  entry: 'hello',
  nodes: [
    { id: 'hello', type: 'line', speaker: 'bartender', text: 'Evening, kid.', next: 'known' },
    { id: 'known', type: 'branch', if: [{ flag: 'regular' }], then: 'again', else: 'ask' },
    { id: 'again', type: 'line', speaker: 'bartender', text: 'The usual?', next: null },
    {
      id: 'ask',
      type: 'choice',
      options: [
        { text: 'A job, please.', next: 'job' },
        { text: 'Who plays here?', when: [{ has: 'guitar' }], next: 'gossip' },
        { text: 'Just looking.', when: [{ has: 'string' }], next: null },
      ],
    },
    { id: 'job', type: 'action', effects: [{ set: 'regular', to: true }, { reachGoal: 'job' }], next: 'thanks' },
    { id: 'thanks', type: 'line', speaker: 'player', text: 'Thanks!', next: null },
    { id: 'gossip', type: 'improv' },
  ],
};

/** The fixture content with the conversation added and the bar's look starting it, then saying a line. */
function given(conversation: object = INTRO): Content {
  const copy = structuredClone(files);
  copy['content/conversations/intro.json'] = conversation;
  const bar = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar');
  bar.interactions.unshift({ verb: 'look', effects: [{ converse: 'intro' }, { say: 'Afterwards.' }] });
  return loadContent(copy);
}

/** Applies each command, ticking after each until the player stands still and no wait is left. */
function play(c: Content, state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(c, state, command);
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(c, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
  }
  return { state, events };
}

const inPub = (c: Content, state: Partial<GameState> = {}): GameState => ({ ...newGame(c), room: 'pub', at: { x: 800, y: 550 }, ...state });
const look: Command = { type: 'activate', hotspot: 'bar' };
const lines = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [`${e.by}: ${e.line}`] : []));

describe('a conversation', () => {
  it('opens the panel with its character, says its lines held up, and offers the choices whose conditions hold', () => {
    const c = given();
    const { state, events } = play(c, inPub(c), [look]);
    expect(events).toContainEqual({ type: 'chatStarted', character: 'bartender' });
    expect(lines(events)).toEqual(['bartender: Evening, kid.']);
    expect(events).toContainEqual({ type: 'choiceOffered', character: 'bartender', options: ['A job, please.', 'Who plays here?'] });
    expect(state.choosing).toMatchObject({ conversation: 'intro', node: 'ask' });
    expect(state.chat).toBe('bartender');
    // The rest of the interaction waits for the conversation to end.
    expect(lines(events)).not.toContain('player: Afterwards.');
  });

  it('refuses the room while a choice is offered, and goes on with the option picked', () => {
    const c = given();
    const offered = play(c, inPub(c), [look]).state;
    expect(apply(c, offered, { type: 'activate', hotspot: 'door' }).state).toBe(offered);
    expect(apply(c, offered, { type: 'choose', option: 5 }).state).toBe(offered);
    const { state, events } = play(c, offered, [{ type: 'choose', option: 0 }]);
    expect(events[0]).toEqual({ type: 'chosen', option: 0 });
    expect(lines(events)).toEqual(['player: A job, please.', 'player: Thanks!', 'player: Afterwards.']);
    expect(state.flags['regular']).toBe(true);
    expect(state.goals).toContain('job');
    expect(state.choosing).toBeUndefined();
    expect(state.chat).toBeUndefined();
    expect(events).toContainEqual({ type: 'chatEnded' });
  });

  it('branches on the game: a second time, the regular gets the usual', () => {
    const c = given();
    const { events } = play(c, inPub(c, { flags: { regular: true } }), [look]);
    expect(lines(events)).toEqual(['bartender: Evening, kid.', 'bartender: The usual?', 'player: Afterwards.']);
    expect(events.some((e) => e.type === 'choiceOffered')).toBe(false);
  });

  it('hands over to the character\'s improv at an improv node', () => {
    const c = given();
    const offered = play(c, inPub(c, { inventory: { carried: ['guitar'], pickedUp: [] } }), [look]).state;
    const { state, events } = play(c, offered, [{ type: 'choose', option: 1 }]);
    expect(events).toContainEqual({ type: 'conversationStarted', character: 'bartender' });
    expect(state.talking).toBe('bartender');
    expect(state.chat).toBeUndefined();
  });

  it('ends at a choice with no option to offer', () => {
    const c = given({ ...INTRO, entry: 'ask', nodes: INTRO.nodes.map((n) => (n.id === 'ask' ? { ...n, options: [n.options![2]] } : n)) });
    const { state, events } = play(c, inPub(c), [look]);
    expect(events.some((e) => e.type === 'choiceOffered')).toBe(false);
    expect(state.choosing).toBeUndefined();
    expect(lines(events)).toEqual(['player: Afterwards.']);
  });

  it('stops walking a loop of nodes that never waits', () => {
    const loop = { ...INTRO, entry: 'a', nodes: [{ id: 'a', type: 'branch', if: [], then: 'a', else: null }] };
    const c = given(loop);
    const { events } = play(c, inPub(c), [look]);
    expect(lines(events)).toEqual(['player: Afterwards.']);
  });
});

describe('a conversation from what reaching a goal does', () => {
  it('takes the panel over from the improvised conversation whose trigger reached the goal', () => {
    const copy = structuredClone(files);
    copy['content/conversations/intro.json'] = INTRO;
    copy['content/acts.json'].acts[0].goals[1].onReach = [{ effects: [{ converse: 'intro', at: 'ask' }, { set: 'after', to: true }] }];
    copy['content/characters.json'].characters[0].triggers = [
      { id: 'hired', condition: 'the cat gets the job', onFire: [{ effects: [{ reachGoal: 'job' }] }] },
    ];
    const c = loadContent(copy);
    const talking = inPub(c, { talking: 'bartender' as never });
    const { state, events } = play(c, talking, [{ type: 'trigger', character: 'bartender', trigger: 'hired' }]);
    expect(state.talking).toBeUndefined();
    expect(state.chat).toBe('bartender');
    expect(events).toContainEqual(expect.objectContaining({ type: 'choiceOffered', character: 'bartender' }));
    const done = play(c, state, [{ type: 'choose', option: 0 }]).state;
    expect(done.choosing).toBeUndefined();
    expect(done.chat).toBeUndefined();
    expect(done.flags['after']).toBe(true);
  });
});

describe('conversation files', () => {
  const problems = (conversation: object, more: Record<string, unknown> = {}) =>
    validateContent({ ...structuredClone(files), 'content/conversations/intro.json': conversation, ...more });

  it('reads a conversation, and a converse that names it and its nodes', () => {
    expect(problems(INTRO)).toEqual([]);
  });

  it('reports bad nodes, nexts, speakers, entries and effects by file and field', () => {
    const bad = {
      ...INTRO,
      entry: 'nowhere',
      nodes: [
        { id: 'hello', type: 'line', speaker: 'bouncer', text: 'Hi.', next: 'gone' },
        { id: 'hello', type: 'song' },
        { id: 'act', type: 'action', effects: [{ pickUp: 'guitar' }], next: null },
        { id: 'pick', type: 'choice', options: [] },
      ],
    };
    const fields = problems(bad).map((p) => `${p.field}: ${p.message}`);
    expect(fields).toEqual(
      expect.arrayContaining([
        'entry: "nowhere" is not a node of this conversation',
        'nodes[0].speaker: "bouncer" is not a known character or "player"',
        'nodes[0].next: "gone" is not a node of this conversation',
        'nodes[1].id: is used by another node of this conversation',
        'nodes[1].type: must be line, choice, action, branch, improv',
        "nodes[2].effects[0]: goes only in a hotspot's interactions",
        'nodes[3].options: must have at least one option',
      ]),
    );
  });

  it('reports a converse naming an unknown conversation or node', () => {
    const pub = structuredClone(files['content/rooms/pub.json']);
    pub.hotspots[1].interactions[0].effects = [{ converse: 'outro' }, { converse: 'intro', at: 'bye' }];
    const found = problems(INTRO, { 'content/rooms/pub.json': pub }).map((p) => `${p.field}: ${p.message}`);
    expect(found).toEqual([
      'hotspots[1].interactions[0].effects[0].converse: "outro" is not a known conversation',
      'hotspots[1].interactions[0].effects[1].at: "bye" is not a node of conversation "intro"',
    ]);
  });
});
