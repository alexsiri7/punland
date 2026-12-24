// The written chats the game ships (content/chats.json), which the characters say when Settings >
// Character AI is "Offline".
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import shipped from '../../../src/content/chats.json';
import { type ActId, type WrittenChats, chatNow, newGame } from '../../../src/domain';

const content = loadContent();
const WRITTEN_CHATS = shipped as WrittenChats;

describe('Written chats', () => {
  it('never has the cat ask what no longer makes sense: a member to join, or a name he knows', () => {
    const state = { ...newGame(content), act: '2' as ActId };
    // What the cat can ask, by when it makes sense to.
    const asks = (at: typeof state, character: string) => chatNow(WRITTEN_CHATS, content, at, character)!.topics.map((t) => JSON.stringify(t.when));
    const [notInBand, nameless] = [{ inBand: 'hare-styles' }, { named: 'dolly-partridge' }].map((c) => expect.stringContaining(JSON.stringify({ not: c })));
    const member = { ...state, band: [{ character: 'hare-styles', instrument: 'piano' }] as never };
    expect(asks(state, 'hare-styles')).toContainEqual(notInBand);
    expect(asks(member, 'hare-styles')).not.toContainEqual(notInBand);
    expect(asks(state, 'dolly-partridge')).toContainEqual(nameless);
    expect(asks({ ...state, named: ['dolly-partridge'] as never }, 'dolly-partridge')).not.toContainEqual(nameless);
  });

  it('says what is true now, and records what a reply tells', () => {
    const stage = (character: string, id: string) => WRITTEN_CHATS.chats[character]!.find((s) => s.id === id)!;
    // The hen's hiccups are what "Where can I get a fresh egg?" asks for, and they are over once the egg is laid.
    expect(stage('eggy-pop', 'brief-1').topics.map((t) => t.gives)).toContainEqual([{ learn: 'eggy-hiccups' }]);
    expect(stage('eggy-pop', 'brief-1').when).toContainEqual({ not: { flag: 'egg-laid' } });
    // Mr P. Ano judges the band only once it has rehearsed.
    for (const id of ['brief-16', 'brief-22']) expect(stage('shop-owner', id).when).toContainEqual({ stat: 'practice', atLeast: 1 });
  });

  it('has a written chat for the characters of the game, each line said and every stage checkable', () => {
    const state = newGame(content);
    const ids = Object.keys(WRITTEN_CHATS.chats);
    expect(ids.length).toBeGreaterThan(0);
    for (const [character, stages] of Object.entries(WRITTEN_CHATS.chats)) {
      expect(Object.hasOwn(content.characters, character), character).toBe(true);
      for (const stage of stages) {
        expect(stage.opening.trim(), `${character}/${stage.id}`).not.toBe('');
        for (const topic of stage.topics) {
          expect(topic.ask.trim(), `${character}/${stage.id}`).not.toBe('');
          expect(topic.reply.trim(), `${character}/${stage.id}`).not.toBe('');
        }
      }
      expect(() => chatNow(WRITTEN_CHATS, content, state, character)).not.toThrow();
    }
  });

  it('greets the cat for the moment it is, not as a stranger', () => {
    const start = newGame(content);
    const opening = (state: Partial<typeof start>, character: string) => chatNow(WRITTEN_CHATS, content, { ...start, ...state }, character)?.opening;
    const stage = (character: string, id: string) => WRITTEN_CHATS.chats[character]!.find((s) => s.id === id)!.opening;
    const act = (id: string) => id as ActId;
    expect(opening({ act: act('1'), flags: { 'egg-laid': true } }, 'eggy-pop')).toBe(stage('eggy-pop', 'egg-laid'));
    const show = { act: act('3'), flags: { 'bark-show-seen': true, 'bark-took-elvis-parsley': true } };
    expect(opening(show, 'elvis-parsley')).toBe(stage('elvis-parsley', 'after-song-on-stage'));
    expect(opening({ act: act('3'), flags: { 'bark-on-stage': true } }, 'dobermann')).toBe(stage('dobermann', 'act3-door'));
    expect(opening({ act: act('4-studio') }, 'colonel')).toBe(stage('colonel', 'tea-break'));
    expect(opening({ act: act('4-jingle') }, 'henny-lennox')).toBe(stage('henny-lennox', 'a-year-on'));
    const interview = chatNow(WRITTEN_CHATS, content, { ...start, act: act('4-star') }, 'pidge-hilton')!;
    // On camera she asks and he answers.
    expect(interview.topics.map((t) => t.ask).filter((ask) => ask.endsWith('?'))).toEqual([]);
  });
});
