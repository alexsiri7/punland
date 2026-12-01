import { describe, expect, it, vi } from 'vitest';
import { connectUrl, readAnnieGame, readAnnieLink, withoutToken } from '../../src/app/annie';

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
