import { describe, expect, it } from 'vitest';
import { MAX_SUGGESTIONS, suggested } from '../../src/presentation/ui/dialogue';

const nothing = () => undefined;
const reply = (text: string, mark?: string) => [text, nothing, ...(mark === undefined ? [] : [mark])] as unknown as readonly [string, () => void, string?];
const texts = (list: readonly (readonly [string, () => void, string?])[]) => list.map(([text]) => text);

describe('suggested replies (Alex 2026-12-21: at most four)', () => {
  it('offers everything when there are four or fewer', () => {
    expect(texts(suggested([reply('a'), reply('b'), reply('c')], [reply('Ask for: key')]))).toEqual(['a', 'b', 'c', 'Ask for: key']);
  });

  it('cuts to four, keeping what the character holds, then shows, then a goodbye, then the earliest replies', () => {
    const replies = [reply('a'), reply('Bye.', 'Leave'), reply('b'), reply('Look!', 'Show: guitar'), reply('c')];
    const shows = [reply('Ask for: key')];
    expect(MAX_SUGGESTIONS).toBe(4);
    expect(texts(suggested(replies, shows))).toEqual(['a', 'Bye.', 'Look!', 'Ask for: key']);
  });
});
