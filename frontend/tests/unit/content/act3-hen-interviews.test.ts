// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import shipped from '../../../src/content/chats.json';
import { chatNow, type Command, type GameState, newGame, type WrittenChats } from '../../../src/domain';
import { apply } from '../../../src/rules';

const content = loadContent();
const WRITTEN_CHATS = shipped as WrittenChats;
const HENS = ['henny-lennox', 'cluck-berry', 'egg-sheeran', 'eggy-pop'];

/** `state` after the commands, and whatever plays because of each, is over. */
function play(state: GameState, ...commands: Command[]): GameState {
  let now = state;
  for (const command of commands) {
    let step = apply(content, now, command);
    for (let guard = 0; (step.state.walk || step.state.cue) && guard < 4000; guard++) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
    }
    now = step.state;
  }
  return now;
}

/** In the Co-op, disguised, Bark having taken `band`; his flat is about to be searched. */
function inCoop(...band: string[]): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '3',
    room: 'co-op',
    at: { ...content.rooms['co-op']!.start },
    goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect'],
    addedGoals: ['find-out', 'clear-name', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect', 'find-motive'],
    flags: { ...base.flags, ...Object.fromEntries(band.map((id) => [`bark-took-${id}`, true])) },
    inventory: { carried: ['incognito-glasses', 'map'], pickedUp: [] },
  };
}
const searched = (state: GameState) => play(state, { type: 'devGoal', goal: 'find-motive', reached: true });
const interview = (state: GameState, id: string) =>
  play(state, { type: 'activate', hotspot: id }, { type: 'offer', character: id, trigger: `answer-band-talk-${id}` }, { type: 'leave' });

// The Co-op hens play for Bark in Act 3 like the rest of the old band, so Paws can interview them.
describe("the Co-op hens in Bark's band", () => {
  it.each(HENS)('%s can be interviewed in the Co-op, and tells of the show and the rehearsal room', (id) => {
    const asked = interview(searched(inCoop(...HENS)), id);
    expect(asked.goals).toContain(`interview-${id}`);
    expect(asked.stats['band-interviews']).toBe(1);
    expect(asked.known).toEqual(expect.arrayContaining(['bark-songs-changed', 'bark-flat-rehearsal-room', 'bark-new-song-tonight']));
    expect(asked.addedGoals).toContain('get-pass');
  });

  it('asks a band of nobody but hens for one of them, not all four', () => {
    const before = searched(inCoop(...HENS));
    expect(before.goals).not.toContain('question-band');
    expect(interview(before, 'egg-sheeran').goals).toContain('question-band');
  });

  it('needs no hen when another musician was asked, or when none was in the band', () => {
    const bob = searched(inCoop('bob-marrow', ...HENS));
    expect(bob.goals).not.toContain('question-band');
    const street = { ...bob, room: 'high-street', at: { ...content.rooms['high-street']!.start } };
    const answered = play(street, { type: 'activate', hotspot: 'ask-bob-marrow' }, { type: 'offer', character: 'bob-marrow', trigger: 'answer-band-talk-bob-marrow' }, { type: 'leave' });
    expect(answered.goals).toContain('question-band');
    const none = searched(inCoop('bob-marrow'));
    for (const id of HENS) expect(none.addedGoals).not.toContain(`interview-${id}`);
  });

  it.each(HENS)('%s knows in chat that they play for Bark, only when he took them', (id) => {
    const knows = (state: GameState) =>
      content.characters[id]!.briefs!.filter((b) => b.when?.some((c) => 'flag' in c && c.flag === `bark-took-${id}`)).length === 1 &&
      /Bark/.test(chatNow(WRITTEN_CHATS, content, state, id)!.opening);
    expect(knows(inCoop(id))).toBe(true);
    expect(knows(inCoop())).toBe(false);
  });
});
