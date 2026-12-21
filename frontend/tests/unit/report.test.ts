// Reporting from the dev site (scenes spec, "Reporting from the dev site", Alex 2026-12-21): the
// dev column's Report takes a screenshot, asks what is wrong, and sends both to the Annie project
// the game is played from, with where the player is and the chat open.
import { describe, expect, it, vi } from 'vitest';
import { newGame } from '../../src/domain';
import { loadContent } from '../../src/content';
import { dataUrlBlob, LOG_TAIL, reportButton, reportContext, sendReport, withoutSecrets } from '../../src/app/report';
import { openReport } from '../../src/presentation/ui/report';

const content = loadContent();
const page = { href: 'https://punland.pages.dev/#annie=p1&token=secret&room=pub', userAgent: 'test', width: 1280, height: 800 };
// A 1x1 JPEG's worth of bytes is not needed: any base64 data URL will do for the multipart body.
const shot = `data:image/jpeg;base64,${btoa('jpeg bytes')}`;

describe('Reporting from the dev site', () => {
  it('says where the player is, the chat open with its lines, the dev log’s tail and a save, and never the token', () => {
    const state = newGame(content);
    const chat = { character: 'cop', lines: [{ by: 'player', text: 'Hi' }, { by: 'cop', text: 'Move along.' }] };
    const context = reportContext({ content, state }, chat, page, { sessionId: 's1', markdown: 'x'.repeat(LOG_TAIL + 10) }, new Date('2026-12-21T12:00:00Z'));
    expect(context).toMatchObject({ at: '2026-12-21T12:00:00.000Z', act: state.act, room: state.room, chat, session: 's1', ua: 'test', screen: { w: 1280, h: 800 } });
    expect(context.url).toBe('https://punland.pages.dev/#annie=p1&room=pub');
    expect(JSON.stringify(context)).not.toContain('secret');
    expect((context.log as string).length).toBe(LOG_TAIL + 1);
    expect(context.save).toMatchObject({ room: state.room });
    expect(reportContext({ content, state }, null, page, null)).not.toHaveProperty('chat');
    expect(withoutSecrets('not a url')).toBe('');
  });

  it('sends the words, the context and the screenshot to Annie with the dev site’s token, and says why when it can’t', async () => {
    const fetch = vi.fn(async (_url: string, _init: RequestInit) => new Response('{}', { status: 201 }));
    expect(await sendReport({ project: 'p1', token: 't' }, { text: 'Stuck', context: { room: 'pub' }, screenshot: shot }, fetch as never)).toBeNull();
    const [url, init] = fetch.mock.calls[0]!;
    expect(url).toBe('https://annie.interstellarai.net/api/projects/p1/game/reports');
    expect(init.headers).toEqual({ Authorization: 'Bearer t' });
    const form = init.body as FormData;
    expect(form.get('text')).toBe('Stuck');
    expect(JSON.parse(form.get('context') as string)).toEqual({ room: 'pub' });
    expect((form.get('file') as File).type).toBe('image/jpeg');
    const none = vi.fn(async (_url: string, _init: RequestInit) => new Response('{}', { status: 201 }));
    await sendReport({ project: 'p1', token: 't' }, { text: 'Words only', context: {}, screenshot: null }, none as never);
    expect((none.mock.calls[0]![1].body as FormData).get('file')).toBeNull();
    const refused = vi.fn(async () => new Response('{}', { status: 403 }));
    expect(await sendReport({ project: 'p1', token: 't' }, { text: 'x', context: {}, screenshot: null }, refused as never)).toMatch(/connect it again/i);
    const wrong = vi.fn(async () => new Response(JSON.stringify({ error: 'A report needs a few words or a screenshot' }), { status: 400 }));
    expect(await sendReport({ project: 'p1', token: 't' }, { text: '', context: {}, screenshot: null }, wrong as never)).toBe('Not sent: A report needs a few words or a screenshot.');
    const down = vi.fn(async () => {
      throw new TypeError('offline');
    });
    expect(await sendReport({ project: 'p1', token: 't' }, { text: 'x', context: {}, screenshot: null }, down as never)).toMatch(/could not be reached/);
    expect(dataUrlBlob('nope')).toBeNull();
  });

  it('shows the screenshot and where the player is, sends what is written, and closes once Annie has it', async () => {
    vi.useFakeTimers();
    const send = vi.fn(async () => null);
    const { element } = openReport(document.body, { screenshot: shot, where: 'pub, talking to cop', send });
    expect(element.querySelector('img')?.getAttribute('src')).toBe(shot);
    expect(element.textContent).toContain('pub, talking to cop');
    const text = element.querySelector('textarea')!;
    expect(document.activeElement).toBe(text);
    text.value = '  The cop repeats himself  ';
    element.querySelector<HTMLButtonElement>('.report-send')!.click();
    await vi.runAllTimersAsync();
    expect(send).toHaveBeenCalledWith('The cop repeats himself', true);
    expect(document.body.contains(element)).toBe(false);
    vi.useRealTimers();
  });

  it('keeps the box open with the reason when Annie refuses, asks for words with no screenshot, and Escape closes it', async () => {
    const send = vi.fn(async () => 'Not sent: Annie could not be reached.');
    const { element } = openReport(document.body, { screenshot: null, where: '', send });
    element.querySelector<HTMLButtonElement>('.report-send')!.click();
    expect(send).not.toHaveBeenCalled();
    expect(element.querySelector('.report-status')?.textContent).toMatch(/write what is wrong/i);
    element.querySelector('textarea')!.value = 'Broken';
    element.querySelector<HTMLButtonElement>('.report-send')!.click();
    await vi.waitFor(() => expect(element.querySelector('.report-status')?.textContent).toBe('Not sent: Annie could not be reached.'));
    expect(send).toHaveBeenCalledWith('Broken', false);
    const outside = vi.fn();
    document.addEventListener('keydown', outside);
    element.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(outside).not.toHaveBeenCalled();
    expect(document.body.contains(element)).toBe(false);
    document.removeEventListener('keydown', outside);
  });

  it('takes the screenshot when Report is pressed, before the box opens, and names the chat open', async () => {
    const state = newGame(content);
    const container = document.createElement('div');
    document.body.append(container);
    const screenshot = vi.fn(() => shot);
    const button = reportButton(document, {
      annie: { project: 'p1', token: 't' },
      renderer: { screenshot, canvas: () => document.createElement('canvas') },
      container,
      game: () => ({ content, state }),
      chat: () => ({ character: 'cop', lines: [] }),
    });
    expect(button.textContent).toBe('Report');
    button.click();
    await vi.waitFor(() => expect(document.querySelector('.report')).not.toBeNull());
    expect(screenshot).toHaveBeenCalledTimes(1);
    const box = document.querySelector('.report')!;
    expect(box.querySelector('img')?.getAttribute('src')).toMatch(/^data:image\/jpeg/);
    expect(box.textContent).toContain(`${state.room}, talking to cop`);
    box.remove();
    container.remove();
  });
});
