// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameEvent, type GameState, newGame } from '../../src/domain';
import { apply, type Command, offers } from '../../src/rules';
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

  it('ends where a node takes the player to another room', () => {
    const c = given({
      ...INTRO,
      nodes: INTRO.nodes.map((n) => (n.id === 'job' ? { ...n, effects: [{ goTo: 'street' }] } : n)),
    });
    const offered = play(c, inPub(c), [look]).state;
    const { state, events } = play(c, offered, [{ type: 'choose', option: 0 }]);
    expect(state.room).toBe('street');
    expect(lines(events)).not.toContain('player: Thanks!');
    expect(state.chat).toBeUndefined();
    expect(state.choosing).toBeUndefined();
  });

  // Dialogue spec, "A written chat that closes stays closed": A written chat's answer that closes the chat.
  it('ends at a node that closes the chat, not opening it again with the choice it came from', () => {
    const c = given({
      ...INTRO,
      nodes: INTRO.nodes.map((n) => (n.id === 'job' ? { ...n, effects: [{ closeChat: true }, { set: 'regular', to: true }], next: 'ask' } : n)),
    });
    const offered = play(c, inPub(c), [look]).state;
    const { state, events } = play(c, offered, [{ type: 'choose', option: 0 }]);
    expect(events).toContainEqual({ type: 'chatClosed' });
    expect(events.some((e) => e.type === 'choiceOffered' || e.type === 'chatStarted')).toBe(false);
    expect(state.flags['regular']).toBe(true);
    expect(state.chat).toBeUndefined();
    expect(state.choosing).toBeUndefined();
    expect(lines(events)).toEqual(['player: A job, please.', 'player: Afterwards.']);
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

describe("an improv node's outcomes", () => {
  const withOutcomes = (outcomes: object[]) =>
    given({
      ...INTRO,
      nodes: INTRO.nodes.map((n) => (n.id === 'gossip' ? { ...n, outcomes } : n)),
    });
  const hired = { id: 'hired', when: 'the cat asks for a job', effects: [{ reachGoal: 'job' }], next: 'thanks' };
  /** At the bar with the guitar, the conversation's improv node playing. */
  const improvising = (c: Content) => {
    const offered = play(c, inPub(c, { inventory: { carried: ['guitar'], pickedUp: [] } }), [look]).state;
    return play(c, offered, [{ type: 'choose', option: 1 }]).state;
  };

  it('are the character\'s triggers while the node plays: one taken runs its effects and goes on to its next', () => {
    const c = withOutcomes([hired]);
    const talking = improvising(c);
    expect(talking.talking).toBe('bartender');
    expect(talking.improv).toEqual({ conversation: 'intro', node: 'gossip', after: [{ say: 'Afterwards.' }] });
    const { state, events } = play(c, talking, [{ type: 'trigger', character: 'bartender', trigger: 'hired' }]);
    expect(events).toContainEqual({ type: 'triggerFired', character: 'bartender', trigger: 'hired' });
    expect(state.goals).toContain('job');
    expect(lines(events)).toEqual(['player: Thanks!', 'player: Afterwards.']);
    expect(state.talking).toBeUndefined();
    expect(state.improv).toBeUndefined();
    expect(state.fired).toContain('bartender/hired');
  });

  it('keep what comes after the conversation waiting until the player leaves the improvisation', () => {
    const c = withOutcomes([hired]);
    const talking = improvising(c);
    const { state, events } = play(c, talking, [{ type: 'leave' }]);
    expect(lines(events)).toEqual(['player: Afterwards.']);
    expect(state.improv).toBeUndefined();
  });

  it('are not the character\'s triggers outside the node, and hold only while they are required', () => {
    const c = withOutcomes([{ ...hired, requires: [{ flag: 'regular' }] }]);
    const talking = improvising(c);
    expect(apply(c, talking, { type: 'trigger', character: 'bartender', trigger: 'hired' }).state).toBe(talking);
    const outside = { ...inPub(c), talking: 'bartender' as never, flags: { regular: true } };
    expect(apply(c, outside, { type: 'trigger', character: 'bartender', trigger: 'hired' }).state).toBe(outside);
  });

  it('may be taken without the AI, by the item they name, as an offer of the conversation', () => {
    const c = withOutcomes([{ ...hired, useItem: 'guitar', line: 'A guitarist! You can wash glasses.' }]);
    const talking = improvising(c);
    const { state, events } = play(c, talking, [{ type: 'offer', character: 'bartender', item: 'guitar' }]);
    expect(lines(events)).toContain('bartender: A guitarist! You can wash glasses.');
    expect(state.goals).toContain('job');
  });

  it('are refused with an id of another outcome or of a trigger of the character', () => {
    const copy = structuredClone(files);
    copy['content/characters.json'].characters[0].triggers = [{ id: 'hired', condition: 'x', onFire: [{ effects: [] }] }];
    copy['content/conversations/intro.json'] = {
      ...INTRO,
      nodes: INTRO.nodes.map((n) => (n.id === 'gossip' ? { ...n, outcomes: [hired, { ...hired, id: 'again' }, { ...hired, id: 'again', next: 'gone' }] } : n)),
    };
    const fields = validateContent(copy).map((p) => `${p.field}: ${p.message}`);
    expect(fields).toEqual([
      "nodes[6].outcomes[0].id: is used by one of the character's triggers",
      'nodes[6].outcomes[2].id: is used by another outcome of this node',
      'nodes[6].outcomes[2].next: "gone" is not a node of this conversation',
    ]);
  });
});

describe("an improv node's offline fallback", () => {
  const withNode = (extra: object) =>
    given({ ...INTRO, nodes: INTRO.nodes.map((n) => (n.id === 'gossip' ? { ...n, ...extra } : n)) });
  const improvising = (c: Content) => {
    const offered = play(c, inPub(c, { inventory: { carried: ['guitar'], pickedUp: [] } }), [look]).state;
    return play(c, offered, [{ type: 'choose', option: 1 }]).state;
  };
  const fallback: Command = { type: 'fallback', character: 'bartender' };

  it('says its line and runs its effects once, the improvisation staying open with the outcomes offered', () => {
    const c = withNode({
      fallback: { line: 'Busy night. Want the job?', effects: [{ set: 'asked', to: true }] },
      outcomes: [{ id: 'hired', when: 'the cat asks for a job', line: 'Then grab an apron.', effects: [{ reachGoal: 'job' }], next: null }],
    });
    const talking = improvising(c);
    const { state, events } = play(c, talking, [fallback]);
    expect(events).toContainEqual({ type: 'fellBack', character: 'bartender', line: 'Busy night. Want the job?' });
    expect(state.flags['asked']).toBe(true);
    expect(state.talking).toBe('bartender');
    expect(apply(c, state, fallback).state).toBe(state);
    expect(offers(c, state, 'bartender')).toContainEqual({ kind: 'say', trigger: 'hired', text: 'Then grab an apron.' });
    const taken = play(c, state, [{ type: 'offer', character: 'bartender', trigger: 'hired' }]);
    expect(lines(taken.events)).toContain('bartender: Then grab an apron.');
    expect(taken.state.goals).toContain('job');
  });

  it('goes on at its next node, taking along what waited for the conversation', () => {
    const c = withNode({ fallback: { line: 'Ask me later.', next: 'thanks' } });
    const { state, events } = play(c, improvising(c), [fallback]);
    expect(lines(events)).toEqual(['bartender: Ask me later.', 'player: Thanks!', 'player: Afterwards.']);
    expect(state.talking).toBeUndefined();
    expect(state.improv).toBeUndefined();
  });

  it('does nothing for a node without one', () => {
    const c = given();
    const talking = improvising(c);
    expect(apply(c, talking, fallback).state).toBe(talking);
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

  // Dialogue spec, "Talking to several characters at once" (schema 1.111).
  it("reads what a conversation is titled, and hands it to the panel as the talk opens", () => {
    const c = given({ ...INTRO, title: 'The House Band' });
    const { events } = play(c, inPub(c), [look]);
    expect(events.find((e) => e.type === 'chatStarted')).toMatchObject({ title: 'The House Band' });
    expect(problems({ ...INTRO, title: ' ' }).map((p) => p.field)).toEqual(['title']);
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

  // Dialogue spec, "NPCs show how they feel" (schema 1.42, #499).
  it("reads a line's gesture and mood, plays them with the line, and reports ones not known", () => {
    const felt = { ...INTRO, nodes: INTRO.nodes.map((n) => (n.id === 'hello' ? { ...n, gesture: 'wave', mood: 'smug' } : n)) };
    expect(problems(felt)).toEqual([]);
    const c = given(felt);
    const { events } = play(c, inPub(c), [look]);
    expect(events).toContainEqual(expect.objectContaining({ type: 'said', line: 'Evening, kid.', gesture: 'wave', mood: 'smug' }));
    const bad = { ...INTRO, nodes: INTRO.nodes.map((n) => (n.id === 'hello' ? { ...n, gesture: 'dance', mood: 'angry' } : n)) };
    const fields = problems(bad).map((p) => `${p.field}: ${p.message}`);
    expect(fields).toEqual([
      expect.stringMatching(/^nodes\[0\]\.gesture: must be one of "nod", .*"take"$/),
      expect.stringMatching(/^nodes\[0\]\.mood: must be one of "neutral", "bored", .*"surprised"$/),
    ]);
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

  it('hides a choice option marked once: true after the player picks it', () => {
    const looping = {
      id: 'intro',
      character: 'bartender',
      entry: 'ask',
      nodes: [
        {
          id: 'ask',
          type: 'choice',
          options: [
            { text: 'Are you a long-standing citizen?', once: true, next: 'reply' },
            { text: 'Got a gig?', next: 'gig' },
            { text: 'Bye.', next: null },
          ],
        },
        { id: 'reply', type: 'line', speaker: 'bartender', text: 'Been here forever.', next: 'ask' },
        { id: 'gig', type: 'line', speaker: 'bartender', text: 'Maybe.', next: 'ask' },
      ],
    };
    expect(problems(looping)).toEqual([]);
    const c = given(looping);
    const first = play(c, inPub(c), [look]);
    expect(first.events).toContainEqual({
      type: 'choiceOffered',
      character: 'bartender',
      options: ['Are you a long-standing citizen?', 'Got a gig?', 'Bye.'],
      leaves: [2],
    });
    // Pick the once: true option; when the conversation loops back to `ask`, it is no longer offered.
    const afterOnce = play(c, first.state, [{ type: 'choose', option: 0 }]);
    expect(afterOnce.events).toContainEqual({
      type: 'choiceOffered',
      character: 'bartender',
      options: ['Got a gig?', 'Bye.'],
      leaves: [1],
    });
    // Leave and re-open the conversation: it stays hidden across conversations too.
    const left = play(c, afterOnce.state, [{ type: 'choose', option: 1 }]);
    const reopened = play(c, left.state, [look]);
    expect(reopened.events).toContainEqual({
      type: 'choiceOffered',
      character: 'bartender',
      options: ['Got a gig?', 'Bye.'],
      leaves: [1],
    });
  });
});

describe('an item shown to a character whose talk is a conversation', () => {
  it('plays the conversation, and its improvisation opens with the item shown', () => {
    // Dialogue spec, "Showing a character an item": talking that opens a conversation's
    // improvisation (a `converse`) opens it for an item nothing takes, as a `talk` does.
    const copy = structuredClone(files);
    copy['content/conversations/hello.json'] = {
      id: 'hello',
      character: 'bartender',
      entry: 'hi',
      nodes: [
        { id: 'hi', type: 'line', speaker: 'bartender', text: 'Evening, kid.', next: 'talk' },
        { id: 'talk', type: 'improv' },
      ],
    };
    const hotspot = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bartender');
    hotspot.interactions = [{ verb: 'talk', effects: [{ converse: 'hello' }] }];
    const c = loadContent(copy);
    const state = { ...newGame(c), room: 'pub', at: { x: 700, y: 550 }, inventory: { carried: ['flyer'], pickedUp: [] } };
    const { events } = play(c, state, [{ type: 'select', item: 'flyer' }, { type: 'activate', hotspot: 'bartender' }]);
    expect(events).toContainEqual({ type: 'used', item: 'flyer', hotspot: 'bartender' });
    expect(events).toContainEqual(expect.objectContaining({ type: 'said', line: 'Evening, kid.' }));
    expect(events).toContainEqual({ type: 'conversationStarted', character: 'bartender', item: 'flyer' });
  });
});
