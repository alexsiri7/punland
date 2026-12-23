import { describe, expect, it } from 'vitest';
import { MAX_SUGGESTIONS, suggested } from '../../src/presentation/ui/dialogue';

const nothing = () => undefined;
type Suggestion = Parameters<typeof suggested>[0][number];
const reply = (text: string, mark?: string) => [text, nothing, ...(mark === undefined ? [] : [mark])] as unknown as Suggestion;
const texts = (list: readonly Suggestion[]) => list.map(([text]) => text);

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

  const kind = (text: string, k: 'aside' | 'hint', mark?: string) =>
    [text, nothing, mark, k] as unknown as Suggestion;

  // Alex 2026-12-23: four hint buttons pushed "Is there any work going here?" out of the chat.
  it('never lets hints take the place of a reply that moves the story on', () => {
    const replies = [reply('Milk?'), reply('Work?'), reply('Songs?'), kind('Glass?', 'aside'), reply('Bye.', 'Leave')];
    const hints = [kind('Idea 1?', 'hint'), kind('Idea 2?', 'hint'), kind('Idea 3?', 'hint'), kind('Idea 4?', 'hint')];
    expect(texts(suggested(replies, hints))).toEqual(['Milk?', 'Work?', 'Songs?', 'Bye.']);
  });

  it('gives one hint a place before colour, and more only in spare room', () => {
    const hints = [kind('Idea 1?', 'hint'), kind('Idea 2?', 'hint')];
    const busy = [reply('Work?'), kind('Glass?', 'aside'), kind('Photos?', 'aside'), reply('Bye.', 'Leave')];
    expect(texts(suggested(busy, hints))).toEqual(['Work?', 'Glass?', 'Bye.', 'Idea 1?']);
    expect(texts(suggested([reply('Bye.', 'Leave')], hints))).toEqual(['Bye.', 'Idea 1?', 'Idea 2?']);
  });
});
