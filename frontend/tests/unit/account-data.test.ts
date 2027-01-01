import { describe, expect, it } from 'vitest';
import type { SaveGame } from '../../src/domain/save';
import { deleteData, downloadData } from '../../src/services/accountData';

// Accounts spec, "Your data": nothing but the server's own yes counts as done.
const answering = (answer: () => Response): typeof globalThis.fetch => async () => answer();
const options = (answer: () => Response) => ({ base: 'https://api', fetch: answering(answer) });

const OLD: SaveGame = { version: 1, room: 'opening', savedAt: '2026-11-01T10:00:00.000Z' };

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
    expect(await downloadData('token', OLD, options(broken))).toBe('failed');
  });

  it('has the game from before sign-in added to its saves', async () => {
    const kept = { account: 'a', saves: [{ site: 'prod', slot: 0 }], feedback: [] };
    const file = await downloadData('token', OLD, options(() => Response.json(kept)));
    expect(JSON.parse(await (file as Blob).text())).toEqual({
      ...kept,
      saves: [...kept.saves, { site: null, slot: null, game: OLD, updated_at: OLD.savedAt }],
    });
  });
});
