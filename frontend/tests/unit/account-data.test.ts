import { describe, expect, it } from 'vitest';
import type { SaveGame } from '../../src/domain/save';
import { deleteData, downloadData } from '../../src/services/accountData';

// Accounts spec, "Your data": nothing but the server's own yes counts as done.
const answering = (answer: () => Response): typeof globalThis.fetch => async () => answer();
const options = (answer: () => Response) => ({ base: 'https://api', fetch: answering(answer) });
const OLD_SAVE: SaveGame = { version: 1, room: 'opening', savedAt: '2026-11-01T10:00:00.000Z' };

describe('your data', () => {
  it.each([
    ['the session is over', () => new Response(null, { status: 401 }), 'signed-out'],
    ['the server refuses', () => new Response(null, { status: 503 }), 'failed'],
    ['the server is out of reach', () => { throw new TypeError('network'); }, 'failed'],
  ])('is neither deleted nor downloaded when %s', async (_, answer, outcome) => {
    expect(await deleteData('token', options(answer))).toBe(outcome);
    expect(await downloadData('token', null, options(answer))).toBe(outcome);
  });

  it('is not downloaded when the file breaks off part-way', async () => {
    const broken = () =>
      new Response(
        new ReadableStream({
          start(controller) {
            controller.enqueue(new TextEncoder().encode('{"saves": ['));
            controller.error(new Error('broken off'));
          },
        }),
      );
    expect(await downloadData('token', null, options(broken))).toBe('failed');
    expect(await downloadData('token', OLD_SAVE, options(broken))).toBe('failed');
  });

  it('adds the browser’s old save when included', async () => {
    const server = { account: 'acc', saves: [{ site: 'prod', slot: 0, game: { version: 1, room: 'pub' } }] };
    const got = await downloadData('token', OLD_SAVE, options(() => Response.json(server)));
    expect(got).toBeInstanceOf(Blob);
    const parsed = JSON.parse(await (got as Blob).text());
    expect(parsed).toEqual({
      ...server,
      saves: [
        ...server.saves,
        { site: null, slot: null, game: OLD_SAVE, updated_at: OLD_SAVE.savedAt },
      ],
    });
  });
});
