import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { readContent } from '../../src/content';
import { conditionId, type GameFacts, type KnowledgeId, newGame } from '../../src/domain';
import { createDialoguePanel } from '../../src/presentation/ui/dialogue';
import { BackendDialogue } from '../../src/services/dialogue';
import promptContract from '../fixtures/prompt-contract.json';
import { files } from './fixtures/content';

const turn = { line: 'Evening.', options: [{ text: 'Hi.' }], ended: false };

describe('BackendDialogue', () => {
  it('posts the turn for the player and the game, with what the cat carries, and returns the answer', async () => {
    const calls: [string, RequestInit | undefined][] = [];
    const dialogue = new BackendDialogue({
      game: 'lighthouse',
      base: 'https://api.test',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async (url, init) => {
        calls.push([String(url), init]);
        return new Response(JSON.stringify(turn), { status: 200 });
      },
    });
    expect(await dialogue.turn('bartender', null, ['broken-guitar', 'map'])).toEqual(turn);
    expect(calls).toEqual([
      [
        'https://api.test/dialogue/turn',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: 'Bearer t1' },
          body: JSON.stringify({ game: 'lighthouse', character: 'bartender', reply: null, carrying: ['broken-guitar', 'map'] }),
        },
      ],
    ]);
  });

  it("sends the game's state with the turn, for the character's lines that hold under conditions", async () => {
    let body = '';
    const dialogue = new BackendDialogue({
      game: null,
      base: '',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async (_url, init) => {
        body = String(init?.body);
        return new Response(JSON.stringify(turn), { status: 200 });
      },
    });
    const facts = { carrying: ['guitar'], picked_up: [], gathered: [], flags: { met: true }, stats: {}, act: '1', goals: ['working-guitar'], visited: ['pub'], world: 'street', shown: ['working-guitar'], fired: [], spent: [], pending: [], story: { active: [], reached: ['Bring the guitar'], carrying: ['Guitar'] } };
    await dialogue.turn('sheryl-caw', null, ['guitar'], facts);
    expect(JSON.parse(body)).toMatchObject({ character: 'sheryl-caw', carrying: ['guitar'], state: facts });

    await dialogue.turn('sheryl-caw', null, ['guitar'], facts, 'Guitar', 'saw-working-guitar');
    expect(JSON.parse(body)).toMatchObject({
      character: 'sheryl-caw',
      reply: null,
      showing: 'Guitar',
      fired: 'saw-working-guitar',
    });
  });

  it('answers an ended turn with no line and the reason when the backend is down, refuses or answers something else', async () => {
    // Dialogue spec, "Never silent while a character holds what you need": the panel says why.
    const answering = (respond: () => Promise<Response>) =>
      new BackendDialogue({ game: null, base: '', headers: () => ({ Authorization: 'Bearer t1' }), fetch: respond }).turn('bartender', 'Hi.', []);
    const none = (reason: string) => ({ line: '', options: [], ended: true, reason });
    expect(await answering(() => Promise.reject(new TypeError('offline')))).toEqual(none('offline'));
    expect(await answering(async () => new Response('', { status: 404 }))).toEqual(none('offline'));
    expect(await answering(async () => new Response('', { status: 429 }))).toEqual(none('busy'));
    expect(await answering(async () => new Response('', { status: 401 }))).toEqual(none('signedOut'));
    expect(await answering(async () => new Response('{not json', { status: 200 }))).toEqual(none('offline'));
    const malformed = JSON.stringify({ ...turn, options: 'no' });
    expect(await answering(async () => new Response(malformed, { status: 200 }))).toEqual(none('offline'));
    const unknownReason = JSON.stringify({ ...turn, reason: 'tired' });
    expect(await answering(async () => new Response(unknownReason, { status: 200 }))).toEqual(none('offline'));
    const budget = { ...turn, ended: true, reason: 'budget' };
    expect(await answering(async () => new Response(JSON.stringify(budget), { status: 200 }))).toEqual(budget);
    const badGoalReached = JSON.stringify({ ...turn, goal_reached: 'no' });
    expect(await answering(async () => new Response(badGoalReached, { status: 200 }))).toEqual(none('offline'));
    const badReachesGoal = JSON.stringify({ ...turn, options: [{ text: 'Hi.', reaches_goal: 1 }] });
    expect(await answering(async () => new Response(badReachesGoal, { status: 200 }))).toEqual(none('offline'));
  });

  it('treats legacy goal_reached and reaches_goal fields as optional on the wire', async () => {
    const withLegacy = { line: 'Evening.', options: [{ text: 'Hi.', reaches_goal: false }], goal_reached: false, ended: false };
    const dialogue = new BackendDialogue({
      game: null,
      base: '',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async () => new Response(JSON.stringify(withLegacy), { status: 200 }),
    });
    expect(await dialogue.turn('bartender', null, [])).toEqual(turn);
  });

  it('streams event: delta chunks then event: line then event: done when onPartial is provided', async () => {
    const seenHeaders: Record<string, string>[] = [];
    const encoder = new TextEncoder();
    const sseChunks = [
      'event: delta\ndata: {"text":"Evening, "}\n\n',
      'event: delta\ndata: {"text":"kid."}\n\n',
      'event: line\ndata: {"line":"Evening, kid.","mood":"curious","gesture":"nod"}\n\n',
      'event: done\ndata: {"line":"Evening, kid.","mood":"curious","gesture":"nod","options":[{"text":"Hi."},{"text":"Nice pub."},{"text":"Bye.","leave":true}],"ended":false}\n\n',
    ];
    const dialogue = new BackendDialogue({
      game: null,
      base: 'https://api.test',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async (_url, init) => {
        seenHeaders.push(init?.headers as Record<string, string>);
        const stream = new ReadableStream<Uint8Array>({
          start(controller) {
            for (const chunk of sseChunks) controller.enqueue(encoder.encode(chunk));
            controller.close();
          },
        });
        return new Response(stream, {
          status: 200,
          headers: { 'Content-Type': 'text/event-stream; charset=utf-8' },
        });
      },
    });
    const previews: unknown[] = [];
    const result = await dialogue.turn('bartender', 'Hi!', [], undefined, undefined, undefined, undefined, undefined, (preview) => {
      previews.push(preview);
    });
    expect(seenHeaders[0]?.Accept).toBe('text/event-stream, application/json');
    expect(previews).toEqual([
      { line: 'Evening, ', streaming: true },
      { line: 'Evening, kid.', streaming: true },
      { line: 'Evening, kid.', mood: 'curious', gesture: 'nod' },
    ]);
    expect(result).toEqual({
      line: 'Evening, kid.',
      mood: 'curious',
      gesture: 'nod',
      options: [{ text: 'Hi.' }, { text: 'Nice pub.' }, { text: 'Bye.', leave: true }],
      ended: false,
    });
  });

  it('falls back transparently to plain JSON when the server answers application/json with onPartial', async () => {
    const previews: unknown[] = [];
    const dialogue = new BackendDialogue({
      game: null,
      base: '',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async () =>
        new Response(JSON.stringify(turn), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
    });
    const result = await dialogue.turn('bartender', 'Hi!', [], undefined, undefined, undefined, undefined, undefined, (preview) => {
      previews.push(preview);
    });
    expect(previews).toEqual([]);
    expect(result).toEqual(turn);
  });

  it('retries once without unknown ids on a 400 with detail.unknown, keeping triggers with stale not_yet outstanding, and gives offline on a second 400', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const baseFacts = {
      carrying: [],
      picked_up: [],
      gathered: [],
      flags: {},
      stats: {},
      act: '1',
      goals: [],
      visited: [],
      world: 'street',
      shown: [],
      fired: [],
      spent: [],
      pending: [],
      story: { active: [], reached: [], carrying: [] },
      deals: {
        bartender: [
          { id: 'vouch', state: 'stated' as const, not_yet: 'deadbeef' },
          { id: 'gone-deal', state: 'unrevealed' as const },
        ],
      },
      plan: {
        says: ['aaaaaaaa', 'bbbbbbbb'],
        situation: ['11111111', '22222222'],
        knowsText: ['33333333', '44444444'],
        mustNotReveal: ['55555555', '66666666'],
        must_say: ['77777777', '88888888'],
        goals: ['99999999', '10101010'],
        brief: ['12121212', '13131313'],
        answers: ['keep-ans', 'bad-ans'],
        told: ['keep-told', 'bad-told'],
        triggers: [
          { id: 'keep-me', state: 'open' as const },
          { id: 'old-trig', state: 'open' as const },
          { id: 'stale-ny', state: 'notYet' as const, not_yet: 'cafebabe' },
        ],
        hints: [
          { id: 'goal-a', step: 0 },
          { id: 'goal-b', step: 3 },
          { id: 'get-vouch', step: 0, deal: 'host/vouch' },
        ],
      },
    };
    const unknownPayload: Record<string, string[]> = {
      says: ['bbbbbbbb'],
      situation: ['22222222'],
      knowsText: ['44444444'],
      mustNotReveal: ['66666666'],
      must_say: ['88888888'],
      goals: ['10101010'],
      brief: ['13131313'],
      answers: ['bad-ans'],
      told: ['bad-told'],
      triggers: ['old-trig'],
      trigger_not_yet: ['stale-ny:cafebabe'],
      hints: ['goal-b:3', 'host/vouch:0'],
      deals: ['gone-deal'],
      deal_not_yet: ['vouch:deadbeef'],
    };
    expect(Object.keys(unknownPayload)).toEqual(promptContract.unknown_id_keys);

    const bodies: Record<string, unknown>[] = [];
    const dialogue = new BackendDialogue({
      game: null,
      base: '',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async (_url, init) => {
        bodies.push(JSON.parse(String(init?.body)) as Record<string, unknown>);
        if (bodies.length === 1) {
          return new Response(
            JSON.stringify({
              detail: {
                message: 'unknown ids',
                unknown: unknownPayload,
              },
            }),
            { status: 400 },
          );
        }
        return new Response(JSON.stringify(turn), { status: 200 });
      },
    });
    expect(await dialogue.turn('bartender', 'Hi.', [], baseFacts)).toEqual(turn);
    expect(bodies).toHaveLength(2);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(bodies[1]?.state).toMatchObject({
      deals: { bartender: [{ id: 'vouch', state: 'stated' }] },
      plan: {
        says: ['aaaaaaaa'],
        situation: ['11111111'],
        knowsText: ['33333333'],
        mustNotReveal: ['55555555'],
        must_say: ['77777777'],
        goals: ['99999999'],
        brief: ['12121212'],
        answers: ['keep-ans'],
        told: ['keep-told'],
        triggers: [
          { id: 'keep-me', state: 'open' },
          { id: 'stale-ny', state: 'notYet' },
        ],
        hints: [{ id: 'goal-a', step: 0 }],
      },
    });
    expect((bodies[1]?.state as GameFacts).plan?.triggers?.[1]).not.toHaveProperty('not_yet');

    // A second 400 stops after one retry and returns offline.
    let attempts = 0;
    const alwaysBad = new BackendDialogue({
      game: null,
      base: '',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async () => {
        attempts += 1;
        return new Response(
          JSON.stringify({ detail: { message: 'unknown ids', unknown: { says: ['aaaaaaaa'] } } }),
          { status: 400 },
        );
      },
    });
    expect(await alwaysBad.turn('bartender', 'Hi.', [], baseFacts)).toEqual({
      line: '',
      options: [],
      ended: true,
      reason: 'offline',
    });
    expect(attempts).toBe(2);

    // Other 400s (no detail.unknown object) do not retry.
    let plainAttempts = 0;
    const plainBad = new BackendDialogue({
      game: null,
      base: '',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async () => {
        plainAttempts += 1;
        return new Response(JSON.stringify({ detail: 'bad request' }), { status: 400 });
      },
    });
    expect(await plainBad.turn('bartender', 'Hi.', [], baseFacts)).toEqual({
      line: '',
      options: [],
      ended: true,
      reason: 'offline',
    });
    expect(plainAttempts).toBe(1);
    warn.mockRestore();
  });

  it('sends the compiled prompt plan with holding condition ids, answers and told from a live session turn', async () => {
    const json = structuredClone(files) as Record<string, any>;
    const bartender = (json['content/characters.json'].characters as any[]).find(
      (c) => c.id === 'bartender',
    );
    bartender.knows = ['k-open', 'k-told'];
    bartender.triggers = [
      {
        id: 'serve-drink',
        condition: 'the cat asks for a drink',
        when: [{ flag: 'ready' }],
        onFire: [{ effects: [] }],
      },
    ];
    json['content/says.json'] = {
      says: [{ when: [{ flag: 'news' }], text: 'Big news in town.' }],
    };
    json['content/knowledge.json'] = {
      questions: [
        { id: 'q-open', text: 'Where is the gig?', opensWhen: [{ flag: 'ready' }] },
        { id: 'q-told', text: 'Who runs the pub?', opensWhen: [{ flag: 'ready' }] },
      ],
      knowledge: [
        {
          id: 'k-open',
          answers: ['q-open'],
          fact: 'The gig is on Friday.',
          line: 'Friday night.',
        },
        {
          id: 'k-told',
          answers: ['q-told'],
          fact: 'The bartender runs the pub.',
          line: 'I run the place.',
        },
      ],
    };
    json['content/sheets.json'] = {
      bartender: {
        situation: [[{ flag: 'ready' }], [{ flag: 'nope' }]],
        brief: [[{ flag: 'ready' }]],
      },
    };
    const loaded = readContent(json);
    if (!loaded.content) throw new Error(loaded.issues.map((p) => p.message).join('; '));
    const wiredContent = loaded.content;

    const pub = wiredContent.rooms.pub!;
    const spot = pub.hotspots.find((h) => 'entity' in h.target && h.target.entity === 'bartender')!;
    const session = new GameSession(
      wiredContent,
      {
        ...newGame(wiredContent),
        room: 'pub',
        at: { ...spot.walkTo },
        flags: { news: true, ready: true },
        known: ['k-told' as KnowledgeId],
      },
      { save: async () => {} },
    );
    const received: (GameFacts | undefined)[] = [];
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async (_character, _reply, _carrying, facts) => {
          received.push(facts);
          return turn;
        },
      },
      { left: () => {} },
    );
    document.body.append(panel.element);
    try {
      session.dispatch({ type: 'activate', hotspot: spot.id });
      session.dispatch({ type: 'tick', dtMs: 5000 });
      await vi.waitFor(() => expect(received).toHaveLength(1));
      expect(received[0]?.plan).toEqual({
        says: [conditionId([{ flag: 'news' }])],
        situation: [conditionId([{ flag: 'ready' }])],
        brief: [conditionId([{ flag: 'ready' }])],
        triggers: [{ id: 'serve-drink', state: 'open' }],
        answers: ['k-open'],
        told: ['k-told'],
      });
    } finally {
      panel.element.remove();
    }
  });

  it('retries directWeek once without unknown says ids on a 400', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const facts = {
      carrying: [],
      picked_up: [],
      gathered: [],
      flags: {},
      stats: {},
      act: '2',
      goals: [],
      visited: [],
      world: 'street',
      shown: [],
      fired: [],
      spent: [],
      pending: [],
      story: { active: [], reached: [], carrying: [] },
      plan: { says: ['aaaaaaaa', 'bbbbbbbb'] },
    };
    const bodies: Record<string, unknown>[] = [];
    const dialogue = new BackendDialogue({
      game: null,
      base: '',
      headers: () => ({ Authorization: 'Bearer t1' }),
      fetch: async (_url, init) => {
        bodies.push(JSON.parse(String(init?.body)) as Record<string, unknown>);
        if (bodies.length === 1) {
          return new Response(
            JSON.stringify({ detail: { message: 'unknown ids', unknown: { says: ['bbbbbbbb'] } } }),
            { status: 400 },
          );
        }
        return new Response(JSON.stringify({ moves: [], news: ['Quiet week.'] }), { status: 200 });
      },
    });
    const res = await dialogue.directWeek(
      {
        week: 1,
        seed: 1,
        bandSize: 2,
        members: [],
        rivalStanding: 'behind',
        scores: [],
        legalMoves: { leave: [], poach: [], join: [], swings: [] },
        bounds: { maxSwing: 5, maxLeaves: 1, maxJoins: 1, maxMoves: 2, minBand: 1 },
      },
      facts,
    );
    expect(res).toEqual({ moves: [], news: ['Quiet week.'] });
    expect(bodies).toHaveLength(2);
    expect(warn).toHaveBeenCalledTimes(1);
    expect((bodies[1]?.state as { plan: { says: string[] } }).plan.says).toEqual(['aaaaaaaa']);
    warn.mockRestore();
  });
});
