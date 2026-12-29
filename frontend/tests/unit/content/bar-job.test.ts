// Alex 2026-12-23, stuck at the bar: told of the job before the bartender offered it, with four hints unlocked,
// the hint buttons pushed every question out of the written chat.
import { describe, expect, it } from 'vitest';
import { type ActId, type GameState, type WrittenChats, chatNow, newGame } from '../../../src/domain';
import { loadContent } from '../../../src/content';
import { apply, offers } from '../../../src/rules';
import { writtenChats } from '../../../src/app/writtenChats';
import { suggested } from '../../../src/presentation/ui/dialogue';
import shipped from '../../../src/content/chats.json';
import type { DialogueBackend } from '../../../src/presentation/ui';
import { nonEmpty, triggerIn } from './files';

const content = loadContent();
const WRITTEN_CHATS = shipped as WrittenChats;
const online = { turn: async () => null } as unknown as DialogueBackend;

describe('Asking the bartender for work once the job is on the goals list', () => {
  const state: GameState = {
    ...newGame(content),
    act: '1' as ActId,
    flags: { arrived: true },
    room: 'pub',
    talking: 'bartender',
    addedGoals: ['become-star', 'play-crows', 'convince-russell', 'lives-here', 'get-approval', 'fix-guitar', 'get-address', 'get-job'],
    goals: ['arrival'],
    steps: 18,
    known: ['landlord-own'],
  };
  const session = { content, state, offers: () => offers(content, state, 'bartender') };

  it('keeps the question in reach among four hints', async () => {
    const turn = await writtenChats(session, online, () => true, async () => WRITTEN_CHATS).turn('bartender', null, []);
    const replies = turn!.options.map((o) => [o.text, () => undefined, o.leave ? 'Leave' : undefined, o.aside ? 'aside' : undefined] as const);
    const hints = offers(content, state, 'bartender')
      .filter((o) => o.kind === 'hint')
      .map((o) => [o.text, () => undefined, undefined, 'hint'] as const);
    expect(hints).toHaveLength(4);
    expect(suggested(replies, hints).map(([text]) => text)).toContain(nonEmpty(triggerIn(content, 'bartender', 'offered-job').ask, 'ask on bartender/offered-job'));
  });

  it('gives every chore once the trial goal shows, however it got there', () => {
    const topic = chatNow(WRITTEN_CHATS, content, state, 'bartender')!.topics.find((t) => t.gives?.some((e) => 'addGoal' in e && e.addGoal === 'do-chores'))!;
    const told = apply(content, state, { type: 'gifts', character: 'bartender', gives: topic.gives! }).state;
    // A watch's effects wait for the chat to be over.
    const next = apply(content, told, { type: 'leave' }).state;
    expect(next.flags['job-offered']).toBe(true);
    expect(next.addedGoals).toEqual(expect.arrayContaining(['do-chores', 'connect-amps', 'clean-bathroom', 'cook-for-chef']));
  });
});

