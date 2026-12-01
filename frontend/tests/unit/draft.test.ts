import { describe, expect, it } from 'vitest';
import { draftFragment, readDraft, startState } from '../../src/app/draft';
import { loadContent } from '../../src/content';

describe('a draft played from Annie', () => {
  it('reads back what Annie packs into the fragment', async () => {
    const draft = { files: { 'manifest.json': { game: 'g' } }, start: { room: 'pub', cutscene: 2 } };
    expect(await readDraft(await draftFragment(draft))).toEqual({ draft });
  });

  it('has none when the fragment carries none', async () => {
    expect(await readDraft('')).toBeNull();
    expect(await readDraft('#other=1')).toBeNull();
  });

  it('says a damaged or malformed draft is so', async () => {
    expect(await readDraft('#draft=@@@')).toEqual({ problems: [expect.stringMatching(/damaged/)] });
    const noRoom = await draftFragment({ files: {}, start: {} as never });
    expect(await readDraft(noRoom)).toEqual({ problems: ['draft start.room: must be a room id'] });
    const badCutscene = await draftFragment({ files: {}, start: { room: 'pub', cutscene: -1 } });
    const both = await draftFragment({ files: {}, start: { room: 'pub', cutscene: 0, talk: 'bartender' } });
    expect(await readDraft(both)).toEqual({ problems: ['draft start: a cutscene or a conversation, not both'] });
    expect(await readDraft(badCutscene)).toEqual({ problems: ['draft start.cutscene: must be a whole number'] });
  });

  it('starts a new game in its room, with only a cutscene that room has', () => {
    const content = loadContent();
    const start = startState(content, { room: 'music-shop', cutscene: 0 });
    expect(start).toMatchObject({ state: { room: 'music-shop', at: content.rooms['music-shop']!.start, visited: ['music-shop'] } });
    expect(startState(content, { room: 'music-shop', cutscene: 5 })).toEqual({ problem: 'draft start.cutscene: music-shop has no cutscene 5' });
    expect(startState(content, { room: 'pub', talk: 'nobody' })).toEqual({ problem: 'draft start.talk: "nobody" is not a character of this game' });
    expect(startState(content, { room: 'pub', talk: 'bartender' })).toMatchObject({ state: { room: 'pub' } });
    expect(startState(content, { room: 'nowhere' })).toEqual({ problem: 'draft start.room: "nowhere" is not a room of this game' });
  });
});
