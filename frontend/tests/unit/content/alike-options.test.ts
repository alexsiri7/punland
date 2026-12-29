// Dev-site report cmy48ecot (Alex 2026-12-26): "Sometimes there's two different options that are the
// same in chats". The story's questions and each stage of a written chat are worded apart, so the
// same question was offered twice (dialogue spec, "One question, offered once").
import { describe, expect, it } from 'vitest';
import { type ActId, type ChatStage, type DialogueTurn, type GameState, heldOffers, type Offer, newGame } from '../../../src/domain';
import { loadContent } from '../../../src/content';
import { offers } from '../../../src/rules';
import { alike, covers, retells } from '../../../src/app/alike';
import { gameChats, writtenChats } from '../../../src/app/writtenChats';
import shipped from '../../../src/content/chats.json';
import type { DialogueBackend } from '../../../src/presentation/ui';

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
    ['What do you do here?', 'What do you do around here?'],
  ])('knows "%s" and "%s" for one', (a, b) => expect(alike(a, b)).toBe(true));

  it.each([
    ['Whose red guitar is that in the window?', 'How much is the red guitar in the window?'],
    ['Can you fix my guitar?', 'How much would it cost to fix my guitar?'],
    ['Who are those three crows on the perch?', 'What do those three crows up on the perch drink?'],
    ['What did you make of the new song?', "What do you make of Bark Anthony's new songs?"],
    ['Where do I get a string for my guitar?', 'Was that really the last guitar string?'],
    ['So how do I get the street humming my tunes?', 'How will you know when the street is humming them?'],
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
    visited: ['feed'] as never,
    talking: 'pub-regular-goat',
    flags: { arrived: true, 'online-open': true, 'band-name-asked': true },
    addedGoals: ['become-star', 'help-close', 'prime-slot', 'make-page'],
    goals: ['help-close'],
    known: ['prime-slot-ideas', 'found-lost-phone'] as unknown as NonNullable<GameState['known']>,
  });
  const page = offers(content, billy, 'pub-regular-goat').flatMap((o) =>
    o.kind === 'say' && o.trigger === 'answer-bird-place-plot' ? [o.text] : [],
  )[0]!;
  const bird = (shipped.chats['pub-regular-goat'] as { id: string; topics: { ask: string }[] }[]).find((s) => s.id === 'act2-billy-feed')!.topics[0]!.ask;

  it("asks Billy how to set the page up once, and not again once he has said", async () => {
    let held = offers(content, billy, 'pub-regular-goat');
    const chat = chatWith('pub-regular-goat', billy, undefined, () => held);
    const first = await chat(null);
    expect(first).toContain(page);
    expect(first).not.toContain(bird);
    expect(await chat(page)).not.toContain(bird);
    // Once the story has nothing to ask there, a new conversation has the chat's own wording again.
    held = [];
    expect(await chat(null)).toContain(bird);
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
    const hiredAsks = new Set(
      offers(content, done, 'bartender').flatMap((o) =>
        o.kind === 'say' && (o.trigger === 'hired' || o.trigger === 'answer-job-hired') ? [o.text] : [],
      ),
    );
    expect(hiredAsks.size).toBeGreaterThanOrEqual(1);
    const first = (await chat(null)).filter((text) => hiredAsks.has(text));
    expect(first).toHaveLength(1);
    expect((await chat(first[0]!)).filter((text) => hiredAsks.has(text))).toEqual([]);
  });

  it('leaves the second wording out of the buttons too, before and after the first is asked', async () => {
    const say = (trigger: string, text: string): Offer => ({ kind: 'say', trigger, text });
    const both = [say('hired', 'All the chores are done. Do I get the job?'), say('answer-job-hired', 'The chores are done. Do I get the job?')];
    const state = at({ act: '1' as ActId, talking: 'bartender', goals: ['do-chores'], addedGoals: ['become-star', 'get-job', 'do-chores', 'hired'] });
    const chats = writtenChats({ content, state, offers: () => both }, online, () => true, gameChats(content));
    const held = (turn: DialogueTurn | null) => heldOffers(turn!, turn!.reason, both).map((o) => (o.kind === 'say' ? o.text : ''));
    const first = await chats.turn('bartender', null, []);
    expect(first!.options.map((o) => o.text)).toContain('All the chores are done. Do I get the job?');
    expect(first!.folded).toEqual(['answer-job-hired']);
    expect(held(first)).toEqual([]);
    const asked = await chats.turn('bartender', 'All the chores are done. Do I get the job?', []);
    expect(asked!.folded).toEqual(['answer-job-hired']);
    // The one asked has fired by the time the panel shows its buttons; the other is still held back.
    expect(held(asked)).not.toContain('The chores are done. Do I get the job?');
  });

  it('never leaves out a topic that gives something, though its twin was asked', async () => {
    const gift = { ask: 'Have you ever performed yourself?', reply: 'Here.', gives: [{ set: 'arrived', to: true }] as never };
    const twin = { ask: 'Did you ever perform yourself?', reply: 'Once.' };
    const stages: ChatStage[] = [{ id: 'base', opening: '', topics: [twin] }];
    const session = { content, state: at({}), offers: () => [] };
    const chats = writtenChats(session, online, () => true, async () => ({ chats: { 'sheryl-caw': stages } }));
    const say = async (text: string | null) => (await chats.turn('sheryl-caw', text, []))!.options.map((o) => o.text);
    await say(null);
    chats.rewrite('sheryl-caw', { id: 'base', opening: '', topics: [twin, gift] });
    expect(await say(twin.ask)).toContain(gift.ask);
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

// Blind run 2026-12-27: each stage tells the same colour in its own words, so Sheryl told of the swan twice in one chat.
describe('What a character has told already', () => {
  const swan = { ask: 'Were you ever a singer yourself?', reply: 'I sang backing vocals in the big clubs across town, and one night I shared a stage with a famous swan.' };
  const again = { ask: 'Did you ever perform yourself?', reply: 'I sang backing vocals in all the big clubs, and one night, darling, I sang beside a famous swan.' };
  const pub = { ask: 'How did you end up running this pub?', reply: 'Father retired, so my brothers and I took over his perch.' };
  const stage = (id: string, topics: ChatStage['topics']): ChatStage => ({ id, opening: '', topics });

  it('knows the same story in other words, and not by a catchphrase', () => {
    expect(retells(swan, again)).toBe(true);
    expect(retells(swan, pub)).toBe(false);
    expect(
      retells(
        { ask: 'Do you ever take those sunglasses off?', reply: 'Never, son. A star keeps his shades on. Thank you, thank you very munch.' },
        { ask: 'Any advice for the band?', reply: 'Curl the leaf, son, and never follow a gull. Thank you, thank you very munch.' },
      ),
    ).toBe(false);
  });

  it('is not offered again in that conversation, nor in the next while there is something new', async () => {
    const say = chatWith('sheryl-caw', at({ act: '1' as ActId }), [stage('a', [swan, again, pub])], () => []);
    // Of the two, side by side, only the first is offered.
    expect(await say(null)).toEqual([swan.ask, pub.ask, 'See you around.']);
    expect(await say(swan.ask)).not.toContain(again.ask);
    expect(await say(pub.ask)).not.toContain(again.ask);
    const next = await say(null);
    // Nothing new is left, so a clue can be asked for again.
    expect(next).toContain(pub.ask);
  });

  it('comes back at a later visit only when it is of this point in the story, not colour that always holds', async () => {
    const map = { ask: 'Did you mark the right street?', reply: 'I marked a street.' };
    const say = chatWith('sheryl-caw', at({ act: '1' as ActId }), [stage('base', [swan, pub]), { ...stage('now', [map]), when: [{ act: '1' as ActId }] }], () => []);
    for (const ask of [null, swan.ask, pub.ask, map.ask]) await say(ask);
    expect(await say(null)).toEqual([map.ask, 'See you around.']);
  });

  it('is read as things stand after a reply that gives something: a question it settles is gone', async () => {
    const given = { ask: 'Have you a map?', reply: 'Take mine.', gives: [{ set: 'arrived', to: true }] as never };
    const before = { ...stage('before', [given, { ask: 'Where can I find a map?', reply: 'Ask about.' }]), when: [{ not: { flag: 'arrived' } }] as never };
    const say = chatWith('sheryl-caw', at({ flags: {}, talking: 'sheryl-caw' as never }), [before, stage('base', [pub])], () => []);
    expect(await say(null)).toContain('Where can I find a map?');
    expect(await say(given.ask)).toEqual([pub.ask, 'See you around.']);
  });
});
