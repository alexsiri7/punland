import { describe, expect, it } from 'vitest';
import { BackendDialogue } from '../../src/services/dialogue';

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
});
