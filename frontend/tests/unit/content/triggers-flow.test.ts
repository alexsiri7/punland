import { afterEach, describe, expect, it } from 'vitest';
import type { DialogueTurn } from '../../../src/domain';
import { type HeadlessGame, type OnTurn, startHeadlessGame } from '../support/headlessGame';

// Acceptance tests migrated from tests/e2e/triggers.spec.ts: covers Act 1 written
// conversations, offline triggers, AI fallback/budget/turns offers, Milktini, and
// mid-chat Show flows through real playGame() + loadContent() + FakeRenderer.

const OPTIONS = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text }));
const withoutTheModel = (line: string, reason: NonNullable<DialogueTurn['reason']>) => (): DialogueTurn => ({
  line,
  options: [],
  ended: true,
  reason,
});

const russellsOtherGoals = ['get-approval', 'do-chores', 'hired', 'get-job', 'get-address'];
const BUSK_PERMIT = ['busk-permit-2', 'busk-permit-5', 'busk-permit-6'] as const;

let current: HeadlessGame | null = null;
afterEach(() => {
  current?.destroy();
  current = null;
});

async function inThePub(
  items: string[] = ['broken-guitar', 'map'],
  flags: Record<string, boolean> = {},
  goals: string[] = [],
  onTurn?: OnTurn,
): Promise<HeadlessGame> {
  current = await startHeadlessGame({
    seed: {
      room: 'pub',
      act: '1',
      goals: ['arrival', 'go-crows', 'meet-crows', ...goals],
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
      flags: { 'crows-explained': true, 'talked-sheryl-caw': true, ...flags },
      inventory: { items, pickedUp: ['map'] },
      visited: ['coach-station', 'opening', 'pub'],
    },
    ...(onTurn ? { onTurn } : {}),
  });
  return current;
}

async function atTheBar(flags: Record<string, boolean> = {}, room = 'pub'): Promise<HeadlessGame> {
  current = await startHeadlessGame({
    seed: {
      room,
      act: '1',
      goals: ['arrival', 'go-crows', 'meet-crows'],
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'fix-guitar', 'lives-here'],
      flags: {
        'crows-explained': true,
        'crows-marked': true,
        'talked-sheryl-caw': true,
        'talked-second-crow': true,
        'talked-third-crow': true,
        ...flags,
      },
      inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
      visited: ['coach-station', 'opening', 'pub', 'high-street'],
    },
  });
  return current;
}

async function inTheMusicShop(items: string[], flags: Record<string, boolean> = {}): Promise<HeadlessGame> {
  current = await startHeadlessGame({
    seed: {
      room: 'music-shop',
      act: '1',
      goals: ['arrival', 'go-crows', 'meet-crows'],
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'fix-guitar'],
      stats: { followers: 0, instruments: 1, musicians: 0, practice: 0, money: 20 },
      flags: {
        'crows-explained': true,
        'crows-marked': true,
        'dog-left': true,
        'last-string-bought': true,
        'string-sold-out': true,
        ...flags,
      },
      inventory: { items, pickedUp: ['map'] },
      visited: ['coach-station', 'opening', 'high-street', 'music-shop'],
    },
  });
  return current;
}

async function atTheMayors(items: string[]): Promise<HeadlessGame> {
  current = await startHeadlessGame({
    seed: {
      room: 'mayors-office',
      act: '1',
      goals: ['arrival', 'go-crows', 'meet-crows'],
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'fix-guitar'],
      flags: { 'crows-explained': true, 'crows-marked': true, 'mayor-lead': true, 'talked-mayor': true },
      inventory: { items, pickedUp: ['map'] },
      visited: ['coach-station', 'opening', 'city-hall', 'mayors-office'],
    },
  });
  return current;
}

function triggerLine(g: HeadlessGame, charId: string, trigId: string): string {
  const ch = g.content.characters[charId]!;
  return ch.triggers!.find((t) => t.id === trigId)!.line!;
}

function triggerAsk(g: HeadlessGame, charId: string, trigId: string): string {
  const ch = g.content.characters[charId]!;
  return ch.triggers!.find((t) => t.id === trigId)!.ask!;
}

function nodeText(g: HeadlessGame, convId: string, nodeId: string): string {
  const n = g.content.conversations![convId]!.nodes[nodeId]!;
  return n.type === 'line' ? n.text : '';
}

describe('Act 1 triggers, written chats, and offline fallbacks (real content + playGame)', () => {
  it('Sheryl turns the broken guitar down in her written chat with 0 AI turns', async () => {
    const g = await inThePub(['broken-guitar', 'map'], {}, [], () => ({ line: 'Caw.', options: OPTIONS, ended: false }));
    expect(g.session.state.addedGoals).not.toContain('fix-guitar');
    await g.clickHotspot('sheryl-caw');
    await g.pickNode('sheryl-caw-act1', 'ask-sheryl-branch', 'start');
    await g.pickNodes('sheryl-caw-act1', ['ask-sheryl-2', 'ask-sheryl-3']);
    expect(g.conversation()?.textContent).toContain(nodeText(g, 'sheryl-caw-act1', 'ask-sheryl-3'));
    expect(g.session.state.addedGoals).toContain('fix-guitar');
    await g.pickNode('sheryl-caw-act1', 'start', 'ask-sheryl-c3');
    await g.pickNode('sheryl-caw-act1', null, 'start');
    expect(g.conversation()).toBeNull();
    expect(g.turns).toHaveLength(0);
  });

  it('Edgar asks for a song of his own and agrees when sung the Song Master song', async () => {
    const g = await inThePub();
    await g.clickHotspot('second-crow');
    expect(g.session.state.addedGoals).not.toContain('own-song');
    await g.pickNode('second-crow-act1', 'ask-edgar-branch', 'start');
    await g.pickNodes('second-crow-act1', ['ask-edgar-2', 'ask-edgar-3']);
    expect(g.conversation()?.textContent).toContain(nodeText(g, 'second-crow-act1', 'ask-edgar-3'));
    expect(g.session.state.addedGoals).toContain('own-song');
    g.destroy();

    const g2 = await inThePub(['guitar', 'master-song'], {}, ['bring-cheese']);
    await g2.clickHotspot('second-crow');
    await g2.pickNode('second-crow-act1', 'ret-song-1', 'start');
    await g2.pickNodes('second-crow-act1', ['ret-song-2', 'ret-song-3']);
    expect(g2.conversation()?.textContent).toContain(nodeText(g2, 'second-crow-act1', 'ret-song-3'));
    expect(g2.session.state.goals).toContain('convince-edgar');
  });

  it("Russell sees the Mayor's approval and vouches for the cat (chat + offline item)", async () => {
    const g = await inThePub(['guitar', 'mayors-approval', 'gutter-lane-key'], { 'room-rented': true }, russellsOtherGoals);
    await g.clickHotspot('third-crow');
    await g.pickNode('third-crow-act1', 'ret-seal-1', 'start');
    await g.pickNodes('third-crow-act1', ['ret-seal-2', 'ret-seal-3']);
    expect(g.conversation()?.textContent).toContain(nodeText(g, 'third-crow-act1', 'ret-seal-3'));
    expect(g.session.state.goals).toContain('convince-russell');
    g.destroy();

    const g2 = await inThePub(['guitar', 'mayors-approval', 'gutter-lane-key'], { 'room-rented': true }, russellsOtherGoals);
    await g2.useItemOn('mayors-approval', 'third-crow');
    await g2.skipCue();
    expect(g2.session.state.goals).toContain('convince-russell');
  });

  it('Without the AI, broken guitar on Edgar and Russell adds their condition goals', async () => {
    const g = await inThePub();
    await g.useItemOn('broken-guitar', 'second-crow');
    expect(g.container.dataset.say).toBe(triggerLine(g, 'second-crow', 'asked-for-song'));
    expect(g.session.state.addedGoals).toContain('own-song');
    await g.skipCue();
    await g.useItemOn('broken-guitar', 'third-crow');
    expect(g.container.dataset.say).toBe(triggerLine(g, 'third-crow', 'asked-for-proof'));
    expect(g.session.state.addedGoals).toContain('lives-here');
  });

  it('Bob Marrow marks City Hall and bartender hints music shop without AI', async () => {
    const g = await atTheBar({}, 'high-street');
    await g.clickHotspot('bob-marrow');
    await g.pickNode('bob-marrow-act1', 'herbs-1', 'start');
    expect(g.conversation()?.textContent).toContain(nodeText(g, 'bob-marrow-act1', 'herbs-1'));
    expect(g.conversation()?.textContent).not.toContain(nodeText(g, 'bob-marrow-act1', 'busk-permit-1'));
    await g.pickNode('bob-marrow-act1', 'start', 'herbs-c1');
    await g.pickNode('bob-marrow-act1', 'busk-ask', 'start');
    await g.pickNodes('bob-marrow-act1', BUSK_PERMIT);
    await g.pickNode('bob-marrow-act1', 'start', 'busk-no-guitar-c1');
    await g.pickNode('bob-marrow-act1', null, 'start');
    await g.skipCue();
    expect(g.session.state.flags['mayor-lead']).toBe(true);
    g.destroy();

    const g2 = await atTheBar();
    await g2.useItemOn('broken-guitar', 'bartender');
    expect(g2.session.state.known).toContain('shop-strings');
  });

  it('The cop marks the map once handed to him (written chat and offline item)', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'coach-station',
        act: '1',
        goals: ['arrival'],
        addedGoals: ['become-star'],
        flags: { arrived: true, coach: 'gone' },
        inventory: { items: ['broken-guitar'], pickedUp: [] },
      },
    });
    current = g;
    await g.clickHotspot('map-stand');
    await g.skipCue();
    expect(g.session.state.inventory.carried).toContain('map');
    await g.clickHotspot('cop');
    await g.pickNode('cop-act1', 'crows-where', 'start');
    await g.pickNode('cop-act1', 'mark-map-branch', 'crows-c1');
    expect(g.conversation()?.textContent).toContain(nodeText(g, 'cop-act1', 'has-map-mark'));
    await g.pickNodes('cop-act1', ['has-map-2', 'has-map-3']);
    await g.skipCue();
    expect(g.session.state.flags['crows-marked']).toBe(true);
    g.destroy();

    const g2 = await startHeadlessGame({
      seed: {
        room: 'coach-station',
        act: '1',
        goals: ['arrival'],
        addedGoals: ['become-star'],
        flags: { arrived: true, coach: 'gone' },
        inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
      },
    });
    current = g2;
    await g2.useItemOn('map', 'cop');
    await g2.finishCue();
    await g2.pickNodes('cop-act1', ['has-map-2', 'has-map-3']);
    await g2.skipCue();
    expect(g2.session.state.flags['crows-marked']).toBe(true);
  });

  it("The Mayor grants approval when shown the flat key (chat + offline) and hairbrush gives mane string", async () => {
    const g = await atTheMayors(['broken-guitar', 'map', 'gutter-lane-key']);
    await g.clickHotspot('hairbrush');
    await g.skipCue();
    expect(g.session.state.inventory.carried).toContain('mane-string');
    await g.clickHotspot('mayor');
    await g.pickNodes('mayor-act1', ['m-key-1', 'm-key-2', 'm-key-3', 'm-key-4']);
    await g.skipCue();
    expect(g.session.state.inventory.carried).toContain('mayors-approval');
    g.destroy();

    const g2 = await atTheMayors(['broken-guitar', 'map', 'gutter-lane-key']);
    await g2.useItemOn('gutter-lane-key', 'mayor');
    await g2.skipCue();
    expect(g2.session.state.inventory.carried).toContain('mayors-approval');
  });

  it('Mr P. Ano takes the guitar, strings it with mane hair, and returns it for twenty (chat + offline)', async () => {
    const g = await inTheMusicShop(['broken-guitar', 'map']);
    await g.clickHotspot('shop-owner');
    await g.pickNodes('shop-owner-act1', ['p-take-1', 'p-take-2', 'p-take-3', 'p-take-4']);
    await g.skipCue();
    expect(g.session.state.inventory.carried).toContain('repair-ticket');
    expect(g.session.state.inventory.carried).not.toContain('broken-guitar');
    g.destroy();

    const g2 = await inTheMusicShop(['map', 'repair-ticket', 'mane-string'], { 'guitar-at-shop': true, 'mane-given': true });
    await g2.clickHotspot('shop-owner');
    await g2.pickNodes('shop-owner-act1', ['p-string-1', 'p-string-2', 'p-string-3', 'p-string-4']);
    await g2.pickNode('shop-owner-act1', null, 'start');
    expect(g2.session.state.inventory.carried).not.toContain('mane-string');
    expect(g2.session.state.goals).toContain('new-string');
    g2.destroy();

    const g3 = await inTheMusicShop(['map', 'repair-ticket'], { 'guitar-at-shop': true, 'mane-given': true, 'guitar-strung': true });
    await g3.clickHotspot('shop-owner');
    await g3.pickNode('shop-owner-act1', 'p-pay-branch', 'start');
    await g3.pickNode('shop-owner-act1', 'p-pay-own-2');
    await g3.skipCue();
    expect(g3.session.state.inventory.carried).toContain('guitar');
    expect(g3.session.state.inventory.carried).not.toContain('repair-ticket');
    expect(g3.session.state.goals).toContain('shop-mend');
    g3.destroy();

    // Without the AI, guitar + hair + money
    const g4 = await inTheMusicShop(['broken-guitar', 'map', 'mane-string', 'ingredient-money'], { 'mane-given': true });
    await g4.useItemOn('mane-string', 'shop-owner');
    await g4.skipCue();
    expect(g4.session.state.inventory.carried).not.toContain('broken-guitar');
    await g4.useItemOn('ingredient-money', 'shop-owner');
    await g4.skipCue();
    expect(g4.session.state.inventory.carried).toContain('guitar');
    expect(g4.session.state.goals).toContain('fix-guitar');
  });

  it('handles AI budget/out-of-reach/character-ended states and Milktini ordering (with and without AI)', async () => {
    // Budget spent: still offers serve-milk
    const g = await inThePub([], {}, [], withoutTheModel('The bartender flicks her tail: busy night, kid.', 'budget'));
    await g.clickHotspot('bartender');
    const panel = g.conversation()!;
    expect(panel.textContent).toContain('busy night, kid.');
    expect(panel.textContent).toMatch(/resting for today/i);
    expect(panel.textContent).toContain('You can still show or ask for what you need.');
    await g.pickChoice(triggerAsk(g, 'bartender', 'serve-milk'));
    expect(g.conversation()?.textContent).toContain(triggerLine(g, 'bartender', 'serve-milk'));
    expect(g.session.state.inventory.carried).toContain('glass-of-milk');
    g.destroy();

    // Backend out of reach with no remaining offers
    const g2 = await inThePub([], { 'milk-served': true, 'job-offered': true }, [], () => ({
      line: '',
      options: [],
      ended: true,
      reason: 'offline',
    }));
    await g2.clickHotspot('bartender');
    expect(g2.conversation()?.textContent).toMatch(/lost in thought/i);
    expect(g2.conversation()?.textContent).toContain('The conversation is over.');
    await g2.pickChoice('Leave');
    expect(g2.conversation()).toBeNull();
    g2.destroy();

    // Character ends conversation
    const g3 = await inThePub(['broken-guitar', 'map'], {}, [], (body) =>
      body.reply === null
        ? { line: '', options: OPTIONS, ended: false }
        : { line: "That's me done, kid.", options: [], ended: true },
    );
    await g3.clickHotspot('bartender');
    await g3.typeReply('Bye then.');
    expect(g3.conversation()?.textContent).toContain("That's me done, kid.");
    expect(g3.conversation()?.textContent).toContain('The conversation is over.');
    g3.destroy();

    // Ordering milk with AI
    const g4 = await inThePub(['broken-guitar'], {}, [], (body) => {
      if (body.reply === null || !/milk/i.test(body.reply)) return { line: 'Evening, kid.', options: OPTIONS, ended: false };
      return { line: 'One milk, no ice. Purr-fectly chilled.', options: OPTIONS, ended: false, fired: 'serve-milk' };
    });
    await g4.clickHotspot('bartender');
    await g4.typeReply('Could I get a glass of milk?');
    expect(g4.conversation()?.textContent).toContain('Purr-fectly chilled');
    await g4.typeReply('Lovely, thanks.');
    expect((g4.turns.at(-1)?.state as { fired?: string[] })?.fired).toEqual(['bartender/serve-milk']);
    expect(g4.session.state.inventory.carried).toContain('glass-of-milk');
    g4.destroy();

    // Milk without AI (turns exhausted)
    const g5 = await inThePub([], {}, [], withoutTheModel('The bartender flicks her tail: busy night, kid.', 'turns'));
    await g5.clickHotspot('bartender');
    expect(g5.conversation()?.textContent).toMatch(/all your improvised chat for today/i);
    await g5.pickChoice(triggerAsk(g5, 'bartender', 'serve-milk'));
    expect(g5.session.state.inventory.carried).toContain('glass-of-milk');
  });

  it('Show mid-chat with AI off fires licked-plate and shows noUse for unrelated item', async () => {
    const g = await inThePub(
      ['dirty-plate', 'map'],
      {},
      [],
      withoutTheModel('Billy Gruff chews on nothing: show me what you have got.', 'turns'),
    );
    await g.clickHotspot('regular-goat');
    const panel = g.conversation()!;
    expect(panel.textContent).toContain('show me what you have got');

    // Show unrelated map -> noUse line, stays open
    await g.pickChoice(/^Show$/);
    await g.pickChoice(g.content.items['map']!.name);
    expect(panel.textContent).toContain(g.content.items['map']!.noUse!);
    expect(g.session.state.inventory.carried).toContain('dirty-plate');
    expect(panel.textContent).not.toContain('The conversation is over.');

    // Show dirty plate -> fires licked-plate
    await g.pickChoice(/^Show$/);
    await g.pickChoice(g.content.items['dirty-plate']!.name);
    expect(panel.textContent).toContain(triggerLine(g, 'pub-regular-goat', 'licked-plate'));
    expect(g.session.state.inventory.carried).not.toContain('dirty-plate');
  });
});
