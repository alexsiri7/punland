// Telemetry and feedback (openspec/specs/telemetry): the client that batches play events, the
// tracker that turns a game's events and the player's actions into them, and the feedback report.
import { describe, expect, it, vi } from 'vitest';
import { trackPlay } from '../../src/app/telemetry';
import { GameSession } from '../../src/app/session';
import { newGame } from '../../src/domain';
import { createFeedbackView, type FeedbackSender } from '../../src/presentation/ui/feedback';
import { BATCH, SHARING_KEY, Telemetry } from '../../src/services/telemetry';
import { content } from './fixtures/content';

interface Sent {
  url: string;
  body: Record<string, unknown>;
  keepalive: boolean;
}

function fakeFetch(status = 204) {
  const sent: Sent[] = [];
  const fetch = vi.fn(async (url: string, init: RequestInit) => {
    sent.push({ url, body: JSON.parse(String(init.body)) as Record<string, unknown>, keepalive: !!init.keepalive });
    return new Response(status === 204 ? null : '{}', { status });
  });
  return { sent, fetch: fetch as unknown as typeof globalThis.fetch };
}

function memoryStorage(): Pick<Storage, 'getItem' | 'setItem'> {
  const kept = new Map<string, string>();
  return { getItem: (k) => kept.get(k) ?? null, setItem: (k, v) => void kept.set(k, v) };
}

function client(status = 204, storage = memoryStorage()) {
  const { sent, fetch } = fakeFetch(status);
  const telemetry = new Telemetry('punland', {
    base: 'https://api.test',
    headers: () => ({ Authorization: 'Bearer t' }),
    fetch,
    now: () => 1_000,
    storage,
    page: null,
    session: 'session-1',
  });
  return { telemetry, sent, storage };
}

const events = (sent: Sent[]) => sent.flatMap((s) => (s.body.events as { kind: string; data: Record<string, unknown> }[]) ?? []);

describe('Telemetry', () => {
  it('sends queued play events in a batch to the backend, with the game and session', async () => {
    const { telemetry, sent } = client();
    telemetry.track('room', { room: 'pub' });
    telemetry.track('goal', { goal: 'job' });
    await telemetry.flush();
    expect(sent).toHaveLength(1);
    expect(sent[0]!.url).toBe('https://api.test/telemetry');
    expect(sent[0]!.body).toMatchObject({ session: 'session-1', game: 'punland', sent: 1_000 });
    expect(events(sent).map((e) => e.kind)).toEqual(['room', 'goal']);
  });

  it('sends a full batch at once without waiting', async () => {
    const { telemetry, sent } = client();
    for (let i = 0; i < BATCH; i++) telemetry.track('tick', { i });
    await vi.waitFor(() => expect(sent).toHaveLength(1));
  });

  it('keeps events the backend could not take, and sends them later', async () => {
    const { sent, fetch } = fakeFetch(503);
    const telemetry = new Telemetry('punland', { base: '', fetch, storage: memoryStorage(), page: null, now: () => 1 });
    telemetry.track('room', { room: 'pub' });
    await telemetry.flush();
    await telemetry.flush();
    expect(sent).toHaveLength(2);
    expect(events(sent).map((e) => e.kind)).toEqual(['room', 'room']);
  });

  it('sends nothing while the player has turned sharing off, and remembers the choice', async () => {
    const { telemetry, sent, storage } = client();
    telemetry.track('room', { room: 'pub' });
    telemetry.setSharing(false);
    telemetry.track('room', { room: 'street' });
    await telemetry.flush();
    expect(sent).toHaveLength(0);
    expect(storage.getItem(SHARING_KEY)).toBe('off');
    expect(telemetry.sharing()).toBe(false);
  });

  it('sends feedback, and says when it was refused for the day', async () => {
    expect(await client(201).telemetry.feedback('Stuck', { room: 'pub' })).toBe('sent');
    expect(await client(429).telemetry.feedback('Stuck', {})).toBe('limit');
    expect(await client(503).telemetry.feedback('Stuck', {})).toBe('failed');
  });
});

describe('trackPlay', () => {
  function tracked() {
    const { telemetry, sent } = client(201);
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const feedback = trackPlay(session, telemetry, 'new', null);
    return { session, telemetry, sent, feedback };
  }

  function play(session: GameSession, command: Parameters<GameSession['dispatch']>[0]) {
    session.dispatch(command);
    for (let i = 0; i < 200 && (session.state.walk || session.state.cue); i++) session.dispatch({ type: 'tick', dtMs: 100 });
  }

  it('reports the start, where the player goes, what they pick up and what they click with what came of it', async () => {
    const { session, telemetry, sent } = tracked();
    play(session, { type: 'activate', hotspot: 'flyer' });
    play(session, { type: 'activate', hotspot: 'door' });
    await telemetry.flush();
    const kinds = events(sent).map((e) => e.kind);
    expect(kinds[0]).toBe('start');
    expect(events(sent)[0]!.data).toMatchObject({ mode: 'new', room: newGame(content).room, act: newGame(content).act });
    expect(kinds).toContain('pickUp');
    expect(kinds).toContain('room');
    const clicked = events(sent).filter((e) => e.kind === 'interact');
    expect(clicked[0]!.data).toMatchObject({ hotspot: 'flyer' });
    expect(clicked[0]!.data.came).toContain('pickedUp');
  });

  it('reports an item tried on something, and that it came to nothing but a line', async () => {
    const { session, telemetry, sent } = tracked();
    play(session, { type: 'activate', hotspot: 'flyer' });
    session.dispatch({ type: 'select', item: 'flyer' });
    play(session, { type: 'activate', hotspot: 'sign' });
    play(session, { type: 'activate', hotspot: 'door' });
    await telemetry.flush();
    const tried = events(sent).find((e) => e.kind === 'interact' && e.data.item === 'flyer');
    expect(tried?.data).toMatchObject({ hotspot: 'sign', item: 'flyer' });
    expect(tried?.data.came).not.toContain('pickedUp');
  });

  it('sends a heartbeat each minute of active play, naming the act, the room and the open goals', async () => {
    // Requirement: Active play and errors.
    const { telemetry, sent } = client();
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const ticks: (() => void)[] = [];
    const page = {
      addEventListener: () => {},
      setInterval: (fn: () => void) => ticks.push(fn),
      document: { visibilityState: 'visible' },
      innerWidth: 1280,
      innerHeight: 720,
    } as unknown as Window;
    trackPlay(session, telemetry, 'new', page);
    ticks.forEach((tick) => tick());
    await telemetry.flush();
    const beat = events(sent).find((e) => e.kind === 'active');
    expect(beat?.data).toMatchObject({ act: 'one', room: session.state.room, mins: 1 });
    expect(beat?.data.goals).toEqual(session.openGoals().map((g) => g.id));
  });

  it('reports page errors by their type and place in the code, never by their text', async () => {
    // Requirement: Active play and errors. Scenario: A page error.
    const { telemetry, sent } = client();
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const page = Object.assign(new EventTarget(), { setInterval: () => 0 }) as unknown as Window;
    trackPlay(session, telemetry, 'new', page);

    const typed = 'my secret /notes.js:1:2 https://punland.test/?q=piano';
    const thrown = (stack: (message: string) => string) => {
      const error = new SyntaxError(`Unexpected token 'm', "${typed}" is not valid JSON`);
      error.stack = stack(error.message);
      return error;
    };
    const chromium = thrown((m) => `SyntaxError: ${m}\n    at parse (https://punland.test/assets/index-a1.js?v=piano:12:34)`);
    const firefox = thrown(() => 'parse@https://punland.test/assets/index-a1.js:12:34\n');
    page.dispatchEvent(new ErrorEvent('error', { error: chromium, message: chromium.message }));
    page.dispatchEvent(Object.assign(new Event('unhandledrejection'), { reason: firefox }));
    page.dispatchEvent(Object.assign(new Event('unhandledrejection'), { reason: typed }));
    await telemetry.flush();

    const messages = events(sent).filter((e) => e.kind === 'error').map((e) => e.data.message);
    expect(messages).toEqual(['SyntaxError at index-a1.js:12:34', 'SyntaxError at index-a1.js:12:34', 'not an Error']);
  });

  it('sends feedback with where the player is and their recent actions, or without', async () => {
    const { session, feedback, sent } = tracked();
    play(session, { type: 'activate', hotspot: 'flyer' });
    expect(await feedback.send('Where now?', true)).toBe('sent');
    const report = sent.find((s) => s.url.endsWith('/feedback'))!.body;
    expect(report.message).toBe('Where now?');
    const context = report.context as Record<string, unknown>;
    expect(context).toMatchObject({ room: session.state.room, act: session.state.act, items: session.state.inventory.carried });
    expect(context.items).toContain('flyer');
    expect(context.recent).toEqual(expect.arrayContaining([expect.stringContaining('pickUp')]));
    expect(context.save).toBeDefined();
    await feedback.send('Just words', false);
    const bare = sent.filter((s) => s.url.endsWith('/feedback'))[1]!.body.context as Record<string, unknown>;
    expect(bare.room).toBeUndefined();
    expect(bare.save).toBeUndefined();
  });

  it('tracks Eye hints, thoughts, and dev-only dialogue turns + Markdown export', async () => {
    const { telemetry, sent } = client(204);
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const tracker = trackPlay(session, telemetry, 'draft', null, true);
    tracker.log.recordEyeHint({
      room: session.state.room,
      targetKind: 'hotspot',
      targetId: 'flyer',
      text: 'Grab the flyer.',
      goals: ['arrival'],
    });
    tracker.log.recordThought({
      room: session.state.room,
      targetKind: 'map',
      text: 'Check the map.',
    });
    tracker.log.recordTurn({
      character: 'bartender',
      player: 'Anyone hiring?',
      line: 'Prove yourself first.',
      options: ['Sure', 'Maybe later'],
      questions: ['ask-job'],
      offered: ['trial-job'],
      fired: ['answer:trial-job'],
      ended: false,
    });
    await telemetry.flush();
    const kinds = events(sent).map((e) => e.kind);
    expect(kinds).toContain('eyeHint');
    expect(kinds).toContain('thought');
    expect(kinds).toContain('turn');
    const md = tracker.log.markdown();
    expect(md).toContain('# Punland Playtest Log (`session-1`)');
    expect(md).toContain('Eye hint');
    expect(md).toContain('Anyone hiring?');
    expect(md).toContain('Prove yourself first.');
  });

  it('never emits dialogue turn transcripts when verbose is false (production)', async () => {
    const { telemetry, sent } = client(204);
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const tracker = trackPlay(session, telemetry, 'new', null, false);
    tracker.log.recordTurn({
      character: 'bartender',
      player: 'Secret player text',
      line: 'Reply',
      options: [],
      questions: [],
      ended: false,
    });
    tracker.log.recordEyeHint({ room: session.state.room, targetKind: 'map', goals: [] });
    await telemetry.flush();
    const kinds = events(sent).map((e) => e.kind);
    expect(kinds).toContain('eyeHint');
    expect(kinds).not.toContain('turn');
    expect(kinds).not.toContain('said');
  });
});

describe('the feedback report', () => {
  function sender(outcome: 'sent' | 'limit' | 'failed' = 'sent') {
    let sharing = true;
    const send = vi.fn(async () => outcome);
    const it: FeedbackSender = { sharing: () => sharing, setSharing: (on) => void (sharing = on), send };
    return { it, send, sharing: () => sharing };
  }

  it('sends what the player writes, with where they are unless they untick it, and thanks them', async () => {
    const { it: feedback, send } = sender();
    const view = createFeedbackView(document, feedback);
    document.body.append(view.element, view.section);
    expect(view.element.hidden).toBe(true);
    view.section.querySelector<HTMLButtonElement>('.feedback-open')!.click();
    expect(view.isOpen()).toBe(true);
    const text = view.element.querySelector('textarea')!;
    text.value = "  I can't find the map ";
    view.element.querySelector('form')!.requestSubmit();
    await vi.waitFor(() => expect(view.element.textContent).toContain('Thanks!'));
    expect(send).toHaveBeenCalledWith("I can't find the map", true);
    expect(text.value).toBe('');
    view.element.querySelector<HTMLInputElement>('input[type=checkbox]')!.checked = false;
    text.value = 'Again';
    view.element.querySelector('form')!.requestSubmit();
    await vi.waitFor(() => expect(send).toHaveBeenCalledTimes(2));
    expect(send).toHaveBeenLastCalledWith('Again', false);
    view.element.remove();
    view.section.remove();
  });

  it('asks for words before sending an empty report, and closes on Escape', () => {
    const { it: feedback, send } = sender();
    const view = createFeedbackView(document, feedback);
    document.body.append(view.element);
    view.open();
    view.element.querySelector('form')!.requestSubmit();
    expect(send).not.toHaveBeenCalled();
    expect(view.element.textContent).toContain('Write something first.');
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(view.isOpen()).toBe(false);
    view.element.remove();
  });

  it('turns play data sharing off and on from Settings', () => {
    const { it: feedback, sharing } = sender();
    const view = createFeedbackView(document, feedback);
    const box = view.section.querySelector<HTMLInputElement>('input[type=checkbox]')!;
    expect(box.checked).toBe(true);
    box.checked = false;
    box.dispatchEvent(new Event('change'));
    expect(sharing()).toBe(false);
  });
});
