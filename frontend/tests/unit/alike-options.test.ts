// Dev-site report cmy48ecot (Alex 2026-12-26): "Sometimes there's two different options that are the
// same in chats". The story's questions and each stage of a written chat are worded apart, so the
// same question was offered twice (dialogue spec, "One question, offered once").
import { describe, expect, it } from 'vitest';
import { type ActId, type ChatStage, type GameState, type Offer, newGame } from '../../src/domain';
import { loadContent } from '../../src/content';
import { offers } from '../../src/rules';
import { alike, covers } from '../../src/app/alike';
import { gameChats, writtenChats } from '../../src/app/writtenChats';
import type { DialogueBackend } from '../../src/presentation/ui';

const content = loadContent();
const online = { turn: async () => null } as unknown as DialogueBackend;
const at = (over: Partial<GameState>): GameState => ({ ...newGame(content), ...over });

function chatWith(character: string, state: GameState, stages?: readonly ChatStage[], own: () => Offer[] = () => offers(content, state, character)) {
  const session = { content, state, offers: own };
  const chats = writtenChats(session, online, () => true, stages ? async () => ({ chats: { [character]: stages } }) : gameChats(content));
  return async (say: string | null) => (await chats.turn(character, say, []))!.options.map((o) => o.text);
}

describe('Questions that ask the same', () => {
  it.each([
    ['The chores are done. Do I get the job?', 'All the chores are done. Do I get the job?'],
    ["My guitar's broken. Could you fix it?", 'Can you fix my guitar?'],
    ['Whose is the red guitar in your window?', 'Whose red guitar is that in the window?'],
    ['Did you ever perform yourself?', 'Have you ever performed yourself?'],
    ['What is this place?', 'What is this place, exactly?'],
  ])('knows "%s" and "%s" for one', (a, b) => expect(alike(a, b)).toBe(true));

  it.each([
    ['Whose red guitar is that in the window?', 'How much is the red guitar in the window?'],
    ['Can you fix my guitar?', 'How much would it cost to fix my guitar?'],
    ['Who are those three crows on the perch?', 'What do those three crows up on the perch drink?'],
    ['What did you make of the new song?', "What do you make of Bark Anthony's new songs?"],
    ['Where do I get a string for my guitar?', 'Was that really the last guitar string?'],
    ['What can you tell about me just by looking?', 'What are we looking for?'],
  ])('tells "%s" from "%s"', (a, b) => expect(alike(a, b)).toBe(false));

  it('knows a question the story asks in fewer words', () => {
    expect(covers('How do I set up my page online?', 'How do I set up a page on The Bird Place?')).toBe(true);
    expect(covers("What's Bark Anthony like these days?", "What's it like playing in Bark Anthony's band?")).toBe(false);
    expect(covers('How do I set up my page online?', 'What does a band need besides a page?')).toBe(false);
  });
});

describe('One question, offered once', () => {
  const billy = at({
    act: '2' as ActId,
    room: 'feed',
    talking: 'pub-regular-goat',
    flags: { arrived: true, 'online-open': true, 'band-name-asked': true },
    addedGoals: ['become-star', 'help-close', 'prime-slot', 'make-page'],
    goals: ['help-close'],
    known: ['prime-slot-ideas', 'found-lost-phone'] as unknown as NonNullable<GameState['known']>,
  });
  const page = 'How do I set up my page online?';
  const bird = 'How do I set up a page on The Bird Place?';

  it("asks Billy how to set the page up once, and not again once he has said", async () => {
    const chat = chatWith('pub-regular-goat', billy);
    const first = await chat(null);
    expect(first).toContain(page);
    expect(first).not.toContain(bird);
    expect(await chat(page)).not.toContain(bird);
  });

  it('asks the bartender for the job once', async () => {
    const done = at({
      act: '1' as ActId,
      room: 'pub',
      talking: 'bartender',
      flags: { arrived: true, 'job-offered': true, 'crows-explained': true },
      addedGoals: ['become-star', 'get-job', 'do-chores', 'hired'],
      goals: ['connect-amps', 'clean-bathroom', 'cook-for-chef', 'do-chores'],
    });
    const chat = chatWith('bartender', done);
    const first = (await chat(null)).filter((text) => text.includes('Do I get the job?'));
    expect(first).toHaveLength(1);
    expect((await chat(first[0]!)).filter((text) => text.includes('Do I get the job?'))).toEqual([]);
  });

  it('offers one of two stages\' wordings, the one that gives something first, and neither once asked', async () => {
    const stages: ChatStage[] = [
      { id: 'late', opening: '', topics: [{ ask: 'Have you ever performed yourself?', reply: 'Once.' }, { ask: 'Nice mirror.', reply: 'Ta.' }] },
      { id: 'base', opening: '', topics: [{ ask: 'Did you ever perform yourself?', reply: 'Here.', gives: [{ set: 'arrived', to: true }] as never }] },
    ];
    const chat = chatWith('sheryl-caw', at({}), stages, () => []);
    expect(await chat(null)).toEqual(['Did you ever perform yourself?', 'Nice mirror.', 'See you around.']);
    expect(await chat('Did you ever perform yourself?')).toEqual(['Nice mirror.', 'See you around.']);
    // A new conversation offers it again.
    expect(await chat(null)).toContain('Did you ever perform yourself?');
  });
});
