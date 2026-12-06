import { describe, expect, it, vi } from 'vitest';
import { connectUrl, PROJECT_KEY, readAnnieGame, readAnnieLink, rememberedAnnieLink, TOKEN_KEY, withoutToken } from '../../src/app/annie';

describe('a game played straight from Annie', () => {
  it('reads the project, a token to keep and where to start from the fragment', () => {
    expect(readAnnieLink('')).toBeNull();
    expect(readAnnieLink('#annie=cmvm5pb99')).toEqual({ project: 'cmvm5pb99', start: null, token: null });
    expect(readAnnieLink('#annie=p1&token=annie_pat_x&room=pub&cutscene=2')).toEqual({
      project: 'p1',
      token: 'annie_pat_x',
      start: { room: 'pub', cutscene: 2 },
    });
    expect(readAnnieLink('#annie=p1&room=pub&talk=bartender')).toMatchObject({ start: { room: 'pub', talk: 'bartender' } });
    expect(readAnnieLink('#annie=p1&act=two')).toMatchObject({ start: { act: 'two' } });
    expect(readAnnieLink('#annie=p1&room=pub&act=two')).toMatchObject({ start: { room: 'pub', act: 'two' } });
    expect(readAnnieLink('#annie=p1&act=Two!')).toEqual({ problem: 'act: must be an act id' });
    expect(readAnnieLink('#annie=../x')).toEqual({ problem: 'annie: "../x" is not an Annie project id' });
    expect(readAnnieLink('#annie=p1&room=pub&cutscene=-1')).toEqual({ problem: 'cutscene: must be a whole number' });
  });

  it('takes the token out of the address, and sends the start through Annie when connecting', () => {
    expect(withoutToken('https://punland-dev.pages.dev/#annie=p1&token=secret&room=pub')).toBe(
      'https://punland-dev.pages.dev/#annie=p1&room=pub',
    );
    expect(connectUrl('p1', { room: 'pub', talk: 'bartender' })).toBe(
      'https://annie.interstellarai.net/project/p1/dev-site?room=pub&talk=bartender',
    );
    expect(connectUrl('p1', { act: 'two' })).toBe('https://annie.interstellarai.net/project/p1/dev-site?act=two');
  });

  it("reads the export's files with the token, and says when to connect again", async () => {
    const ok = vi.fn(async () =>
      new Response(JSON.stringify({ files: [{ path: 'manifest.json', encoding: 'utf8', content: '{"game":"g"}' }] })),
    );
    expect(await readAnnieGame('p1', 'annie_pat_x', ok)).toEqual({ files: { 'manifest.json': { game: 'g' } } });
    expect(ok).toHaveBeenCalledWith('https://annie.interstellarai.net/api/projects/p1/game/export', {
      headers: { Authorization: 'Bearer annie_pat_x' },
      cache: 'no-store',
    });
    const revoked = async () => new Response('{"error":"Unauthorized"}', { status: 401 });
    expect(await readAnnieGame('p1', 't', revoked)).toMatchObject({ reconnect: true });
    const refused = async () => new Response('{"error":"The game cannot be exported:\\nrooms/pub: no floor"}', { status: 400 });
    expect(await readAnnieGame('p1', 't', refused)).toEqual({
      problems: ['The game cannot be exported:', 'rooms/pub: no floor'],
      reconnect: false,
    });
  });
});

describe('the dev site playing live from Annie', () => {
  const stored = (entries: Record<string, string>) => ({ getItem: (key: string) => entries[key] ?? null });
  const connected = stored({ [PROJECT_KEY]: 'cmvm5pb99000101qux1zltyfa', [TOKEN_KEY]: 'annie_pat_x' });

  it('plays the project this browser was last connected to, on the dev site only, unless ?builtin', () => {
    expect(rememberedAnnieLink(true, '', connected)).toEqual({ project: 'cmvm5pb99000101qux1zltyfa', start: null, token: null });
    expect(rememberedAnnieLink(false, '', connected)).toBeNull();
    expect(rememberedAnnieLink(true, '?builtin', connected)).toBeNull();
  });

  it('plays the built-in game when the browser was never connected', () => {
    expect(rememberedAnnieLink(true, '', stored({}))).toBeNull();
    expect(rememberedAnnieLink(true, '', stored({ [PROJECT_KEY]: 'cmvm5pb99000101qux1zltyfa' }))).toBeNull();
    expect(rememberedAnnieLink(true, '', stored({ [PROJECT_KEY]: 'Not An Id', [TOKEN_KEY]: 't' }))).toBeNull();
    expect(rememberedAnnieLink(true, '', null)).toBeNull();
  });
});
