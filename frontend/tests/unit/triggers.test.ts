// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, readContent, SUPPORTED_SCHEMA } from '../../src/content';
import { type Content, fromSave, type GameState, gameFacts, newGame, toSave } from '../../src/domain';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { edited, files } from './fixtures/content';

// Dialogue spec, "Objectives and triggers": a character sets off a trigger in a conversation
// when it judges its condition met; the rules run it only if it is the character's, its
// conditions hold and it has not fired before.

/** The busker refuses the cat's guitar until it is strung: a trigger in its conversation. */
const withTrigger = (more: Record<string, unknown> = {}) =>
  edited({
    characters: (file) => {
      const busker = file.characters.find((c: { id: string }) => c.id === 'busker');
      busker.playerObjective = 'get a slot to busk beside you';
      busker.briefs = [{ when: [{ not: { goal: 'guitar' } }], text: 'You have not heard the cat play yet.' }];
      busker.triggers = [
        {
          id: 'heard-guitar',
          condition: 'the cat has asked to busk and has played you the guitar',
          when: [{ has: 'guitar' }, { not: { shown: 'guitar' } }],
          onFire: [
            { when: [{ flag: 'loud' }], effects: [{ changeStat: 'fame', by: 5 }] },
            { effects: [{ set: 'heard', to: true }, { addGoal: 'guitar' }] },
          ],
          line: 'That guitar is out of tune! Come back when it plays.',
          useItem: 'guitar',
          ...more,
        },
      ];
      file.characters.find((c: { id: string }) => c.id === 'bartender').triggers = [
        { id: 'heard-guitar', condition: 'never', onFire: [{ effects: [{ set: 'bartender', to: true }] }] },
      ];
    },
    acts: (file) => {
      file.acts[0].goals[0].hidden = true;
    },
    'rooms/pub': (room) => {
      // The busker's own guitar interaction would take the item before the trigger's fallback.
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.interactions = busker.interactions.filter((i: { verb: string }) => i.verb !== 'use');
      busker.interactions.push({ verb: 'talk', effects: [{ talk: 'busker' }] });
    },
  });

const fire = (trigger = 'heard-guitar', character = 'busker'): Command => ({ type: 'trigger', character, trigger });

/** In a conversation with the busker. */
function talking(content: Content, change: Partial<GameState> = {}): GameState {
  return { ...newGame(content), room: 'pub', at: { x: 400, y: 550 }, talking: 'busker', ...change };
}

const fired = (events: GameEvent[]) => events.filter((e) => e.type === 'triggerFired');

describe('a character trigger fired in a conversation', () => {
  it('runs the first reaction that holds, once, and keeps it as fired', () => {
    const content = withTrigger();
    const { state, events } = apply(content, talking(content), fire());
    expect(fired(events)).toEqual([{ type: 'triggerFired', character: 'busker', trigger: 'heard-guitar' }]);
    expect(state.fired).toEqual(['busker/heard-guitar']);
    expect(state.flags).toEqual({ heard: true });
    expect(state.addedGoals).toEqual(['guitar']);
    expect(events).toContainEqual({ type: 'goalAdded', goal: 'guitar' });
    // In the conversation the model has said the line: the rules don't say it again.
    expect(events.some((e) => e.type === 'said')).toBe(false);
    expect(state.talking).toBe('busker');
  });

  it('is refused on a second firing', () => {
    const content = withTrigger({ when: [{ has: 'guitar' }] });
    const once = apply(content, talking(content), fire()).state;
    const again = apply(content, once, fire());
    expect(again.state).toBe(once);
    expect(again.events).toEqual([]);
  });

  it('is refused when its conditions do not hold', () => {
    const content = withTrigger();
    const state = talking(content, { inventory: { carried: [], pickedUp: [] } });
    const result = apply(content, state, fire());
    expect(result.state).toBe(state);
    expect(result.events).toEqual([]);
  });

  it('is refused for an unknown trigger or another character than the one talked to', () => {
    const content = withTrigger();
    const state = talking(content);
    for (const command of [fire('no-such-trigger'), fire('heard-guitar', 'bartender'), fire('heard-guitar', 'nobody')]) {
      const result = apply(content, state, command);
      expect(result.state).toBe(state);
      expect(result.events).toEqual([]);
    }
    // Not in a conversation at all.
    const idle = newGame(content);
    expect(apply(content, idle, fire()).state).toBe(idle);
  });

  it('runs the reaction whose conditions hold', () => {
    const content = withTrigger();
    const { state } = apply(content, talking(content, { flags: { loud: true } }), fire());
    expect(state.stats.fame).toBe(5);
    expect(state.flags).toEqual({ loud: true });
  });
});

describe("a character trigger's item, without the AI", () => {
  const useGuitarOnBusker = (content: Content, state: GameState = { ...newGame(content), room: 'pub', at: { x: 400, y: 550 } }) => {
    let step = apply(content, apply(content, state, { type: 'select', item: 'guitar' }).state, {
      type: 'activate',
      hotspot: 'busker',
    });
    const events = [...step.events];
    while (step.state.walk !== null) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    return { state: step.state, events };
  };

  it('fires the trigger, the character saying its line', () => {
    const content = withTrigger();
    const { state, events } = useGuitarOnBusker(content);
    expect(events).toContainEqual({ type: 'said', line: 'That guitar is out of tune! Come back when it plays.', by: 'busker' });
    expect(fired(events)).toHaveLength(1);
    expect(state.addedGoals).toEqual(['guitar']);
  });

  it("opens the character's chat on the item once the trigger has fired (dialogue spec, \"Showing a character an item\")", () => {
    const content = withTrigger({ when: [{ has: 'guitar' }] });
    const first = useGuitarOnBusker(content).state;
    const { state, events } = useGuitarOnBusker(content, { ...first, saying: null });
    expect(fired(events)).toEqual([]);
    expect(events).toContainEqual({ type: 'conversationStarted', character: 'busker', item: 'guitar' });
    expect(state.talking).toBe('busker');
    expect(state.showing).toBeUndefined();
  });
});

describe('content: objectives, briefs and triggers', () => {
  it('reads them', () => {
    const busker = withTrigger().characters.busker!;
    expect(busker.playerObjective).toBe('get a slot to busk beside you');
    expect(busker.briefs).toEqual([{ when: [{ not: { goal: 'guitar' } }], text: 'You have not heard the cat play yet.' }]);
    expect(busker.triggers?.[0]).toMatchObject({ id: 'heard-guitar', useItem: 'guitar' });
  });

  it('reports bad triggers', () => {
    const copy = structuredClone(files);
    copy['content/characters.json'].characters[1].triggers = [
      { id: 'a', condition: 'x', onFire: [{ effects: [{ goTo: 'street' }] }] },
      { id: 'a', condition: '', onFire: [], useItem: 'banjo', when: [{ goal: 'nope' }] },
    ];
    copy['content/characters.json'].characters[1].briefs = [{ text: '', when: [{ has: 'kazoo' }] }];
    const problems = readContent(copy).issues.map((i) => `${i.field}: ${i.message}`);
    expect(problems).toEqual(
      expect.arrayContaining([
        "characters[1].triggers[0].onFire[0].effects[0]: goes only in a hotspot's interactions",
        "characters[1].triggers[1].id: is used by another of the character's triggers",
        'characters[1].triggers[1].condition: is empty',
        'characters[1].triggers[1].useItem: "banjo" is not a known item',
        'characters[1].triggers[1].when[0].goal: "nope" is not a known goal',
        'characters[1].briefs[0].text: is empty',
        'characters[1].briefs[0].when[0].has: "kazoo" is not a known item',
      ]),
    );
  });
});

describe('fired triggers in saves and in what a turn tells the backend', () => {
  it('saves and resumes them', () => {
    const content = withTrigger();
    const state = apply(content, talking(content), fire()).state;
    expect(toSave(state, content).fired).toEqual(['busker/heard-guitar']);
    expect(fromSave(toSave(state, content), content).fired).toEqual(['busker/heard-guitar']);
    expect(toSave(newGame(content), content).fired).toBeUndefined();
    expect(fromSave({ version: 1, room: 'street' }, content).fired).toEqual([]);
  });

  it('tells the shown goals, the fired triggers and the story in words', () => {
    const content = withTrigger();
    const state = apply(content, talking(content), fire()).state;
    const facts = gameFacts(content, state);
    expect(facts.shown).toEqual(['guitar', 'job']);
    expect(facts.fired).toEqual(['busker/heard-guitar']);
    expect(facts.story).toEqual({ active: ['Fix the guitar', 'Get a job'], reached: [], carrying: ['Guitar'], wearing: [], band: [], at: 'it' });
    expect(facts.flags).toEqual({ heard: true });
  });
});

describe('trigger gate awareness: notYet (schema 1.46)', () => {
  it('supports schema 1.46', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(46);
  });

  it('reads notYet entries with optional conditions (including hidden stats) and warns on digits', () => {
    const copy = structuredClone(files) as Record<string, any>;
    copy['content/stats.json'].stats.push({ id: 'score', name: 'Score', start: 0, hidden: true });
    copy['content/characters.json'].characters[1].triggers = [
      {
        id: 'join-band',
        condition: 'you to join his band',
        when: [{ stat: 'score', atLeast: 400 }],
        notYet: [
          { when: [{ not: { talked: 'bartender' } }], text: 'Nobody at the pub has vouched for him yet.' },
          { text: 'He needs more buzz around town first.' },
        ],
        onFire: [{ effects: [{ set: 'joined', to: true }] }],
      },
    ];
    const ok = readContent(copy);
    expect(ok.issues).toEqual([]);
    expect(ok.warnings).toEqual([]);
    expect(ok.content?.characters.busker?.triggers?.[0]?.notYet).toEqual([
      { when: [{ not: { talked: 'bartender' } }], text: 'Nobody at the pub has vouched for him yet.' },
      { text: 'He needs more buzz around town first.' },
    ]);

    copy['content/characters.json'].characters[1].triggers[0].notYet.push({
      text: 'Come back with a score of 400.',
    });
    const warned = readContent(copy);
    expect(warned.issues).toEqual([]);
    expect(warned.content).not.toBeNull();
    expect(warned.warnings).toEqual([
      {
        file: 'content/characters.json',
        field: 'characters[1].triggers[0].notYet[2].text',
        message: 'contains digits; describe what is needed in words, never as numbers',
      },
    ]);
  });

  it('refuses malformed notYet lists, entries, empty text and invalid conditions', () => {
    const copy = structuredClone(files) as Record<string, any>;
    copy['content/characters.json'].characters[1].triggers = [
      {
        id: 'a',
        condition: 'a',
        notYet: 'nope',
        onFire: [{ effects: [{ set: 'a', to: true }] }],
      },
      {
        id: 'b',
        condition: 'b',
        notYet: ['not-an-object', { text: '  ', when: [{ stat: 'no-stat', atLeast: 10 }] }],
        onFire: [{ effects: [{ set: 'b', to: true }] }],
      },
    ];
    const problems = readContent(copy).issues.map((i) => `${i.field}: ${i.message}`);
    expect(problems).toEqual(
      expect.arrayContaining([
        'characters[1].triggers[0].notYet: must be a list',
        'characters[1].triggers[1].notYet[0]: must be an object',
        'characters[1].triggers[1].notYet[1].text: is empty',
        'characters[1].triggers[1].notYet[1].when[0].stat: "no-stat" is not a known stat',
      ]),
    );
  });
});

describe('showing an item in a conversation (show command)', () => {
  it('fires a matching useItem trigger deterministically without emitting said, and keeps talking', () => {
    const content = withTrigger();
    const { state, events } = apply(content, talking(content), { type: 'show', character: 'busker', item: 'guitar' });
    expect(events).toContainEqual({
      type: 'itemShown',
      character: 'busker',
      item: 'guitar',
      fired: [{ kind: 'trigger', id: 'heard-guitar' }],
      line: 'That guitar is out of tune! Come back when it plays.',
    });
    expect(fired(events)).toEqual([{ type: 'triggerFired', character: 'busker', trigger: 'heard-guitar' }]);
    expect(state.fired).toEqual(['busker/heard-guitar']);
    expect(state.flags).toEqual({ heard: true });
    expect(state.addedGoals).toEqual(['guitar']);
    expect(events.some((e) => e.type === 'said')).toBe(false);
    expect(state.talking).toBe('busker');

    // Showing the same item again does not fire the spent trigger again.
    const again = apply(content, state, { type: 'show', character: 'busker', item: 'guitar' });
    expect(again.events).toEqual([{ type: 'itemShown', character: 'busker', item: 'guitar', fired: [] }]);
    expect(fired(again.events)).toEqual([]);
  });

  it('fires all matching triggers and knowledge answers in order with tagged kinds', () => {
    const copy = structuredClone(files) as Record<string, any>;
    copy['content/knowledge.json'] = {
      questions: [{ id: 'where-strings', text: 'Where do I get strings?', opensWhen: [] }],
      knowledge: [
        {
          id: 'music-shop',
          answers: ['where-strings'],
          fact: 'Try the music shop.',
          line: 'Try the music shop down the road.',
          useItems: ['guitar'],
        },
      ],
    };
    copy['content/characters.json'].characters[1].knows = ['music-shop'];
    copy['content/characters.json'].characters[1].triggers = [
      {
        id: 'first-look',
        condition: 'the cat showed you his guitar',
        when: [{ has: 'guitar' }],
        onFire: [{ effects: [{ set: 'first', to: true }] }],
        line: 'First look.',
        useItem: 'guitar',
      },
      {
        id: 'second-look',
        condition: 'the cat showed you his guitar again',
        when: [{ has: 'guitar' }, { flag: 'first' }],
        onFire: [{ effects: [{ set: 'second', to: true }] }],
        line: 'Second look.',
        useItem: 'guitar',
      },
    ];
    const content = loadContent(copy);
    const { state, events } = apply(content, talking(content), { type: 'show', character: 'busker', item: 'guitar' });
    expect(events).toContainEqual({
      type: 'itemShown',
      character: 'busker',
      item: 'guitar',
      fired: [
        { kind: 'trigger', id: 'first-look' },
        { kind: 'trigger', id: 'second-look' },
        { kind: 'answer', id: 'music-shop' },
      ],
      line: 'First look. Second look. Try the music shop down the road.',
    });
    expect(state.flags).toEqual({ first: true, second: true });
    expect(state.known).toEqual(['music-shop']);
  });

  it('emits itemShown with empty fired for an unrelated carried item', () => {
    const content = withTrigger();
    const start = talking(content, { inventory: { carried: ['guitar', 'flyer'], pickedUp: ['flyer'] } });
    const { state, events } = apply(content, start, { type: 'show', character: 'busker', item: 'flyer' });
    expect(events).toEqual([{ type: 'itemShown', character: 'busker', item: 'flyer', fired: [] }]);
    expect(fired(events)).toEqual([]);
    expect(state.fired).toEqual([]);
  });

  it('refuses when not talking to the character, not carrying the item, or while a cue waits', () => {
    const content = withTrigger();
    const idle = newGame(content);
    expect(apply(content, idle, { type: 'show', character: 'busker', item: 'guitar' }).events).toEqual([]);
    const chat = talking(content);
    expect(apply(content, chat, { type: 'show', character: 'bartender', item: 'guitar' }).events).toEqual([]);
    expect(apply(content, chat, { type: 'show', character: 'busker', item: 'flyer' }).events).toEqual([]);
    const cued = { ...chat, cue: { ms: 500, effects: [], hotspot: null } };
    expect(apply(content, cued, { type: 'show', character: 'busker', item: 'guitar' }).events).toEqual([]);
  });

  it('fires Sheryl Caw saw-working-guitar deterministically in Tune Story content', () => {
    const story = loadContent();
    const start: GameState = {
      ...newGame(story),
      room: 'pub',
      act: '1',
      talking: 'sheryl-caw',
      inventory: { carried: ['guitar', 'map'], pickedUp: ['map'] },
    };
    const { state, events } = apply(story, start, { type: 'show', character: 'sheryl-caw', item: 'guitar' });
    expect(events).toContainEqual({
      type: 'itemShown',
      character: 'sheryl-caw',
      item: 'guitar',
      fired: [{ kind: 'trigger', id: 'saw-working-guitar' }],
      line: 'A guitar that works. Caw! Sheryl Caw agrees: you can play.',
    });
    expect(fired(events)).toEqual([{ type: 'triggerFired', character: 'sheryl-caw', trigger: 'saw-working-guitar' }]);
    expect(state.goals).toContain('working-guitar');
  });
});
