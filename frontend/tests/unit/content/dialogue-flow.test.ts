import { afterEach, describe, expect, it } from 'vitest';
import tinaSheet from '../../../src/content/characters/tina-turnip.json' with { type: 'json' };
import { type DialogueTurn, partId } from '../../../src/domain';
import { type HeadlessGame, type OnTurn, startHeadlessGame } from './headlessGame';

// Acceptance tests migrated from tests/e2e/dialogue.spec.ts: covers conversation panel
// interactions, option buttons (show/leave/typing), written chats, turn state payload,
// and ended/unavailable/limit responses through the real playGame() UI + FakeRenderer.

const OPTIONS = ['Got any work going?', 'Nice pub.', 'Who plays here?'];

function reply(line: string, extra: Partial<DialogueTurn> = {}): DialogueTurn {
  return {
    line,
    options: OPTIONS.map((text) => ({ text })),
    ended: false,
    ...extra,
  };
}

let current: HeadlessGame | null = null;

afterEach(() => {
  current?.destroy();
  current = null;
});

async function inPub(onTurn?: OnTurn): Promise<HeadlessGame> {
  current = await startHeadlessGame({
    seed: {
      room: 'pub',
      act: '1',
      goals: ['arrival', 'go-crows'],
      addedGoals: ['become-star', 'go-crows', 'play-crows'],
      flags: { arrived: true, 'crows-marked': true },
      inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
      visited: ['coach-station', 'opening', 'pub'],
    },
    ...(onTurn ? { onTurn } : {}),
  });
  return current;
}

describe('Dialogue panel and written chats (real content + playGame)', () => {
  it('starts a conversation, sends the opening turn, and renders the AI line', async () => {
    const g = await inPub(() => reply('Another musician. Wipe your paws.'));
    await g.clickHotspot('bartender');
    const panel = g.conversation();
    expect(panel).not.toBeNull();
    expect(panel!.getAttribute('aria-label')).toMatch(/bartender/i);
    expect(panel!.textContent).toContain('Another musician. Wipe your paws.');
    expect(g.turns).toEqual([expect.objectContaining({ character: 'bartender', reply: null })]);
  });

  it('offers three suggested options and sends the chosen option', async () => {
    const g = await inPub((body) => reply(body.reply ? 'Work? Maybe.' : ''));
    await g.clickHotspot('bartender');
    const panel = g.conversation()!;
    const optionButtons = [...panel.querySelectorAll('button')].filter((b) =>
      OPTIONS.some((o) => b.textContent?.includes(o)),
    );
    expect(optionButtons).toHaveLength(3);
    await g.pickChoice(OPTIONS[0]!);
    expect(panel.textContent).toContain(OPTIONS[0]!);
    expect(panel.textContent).toContain('Work? Maybe.');
    expect(g.turns.map((t) => t.reply)).toEqual([null, OPTIONS[0]]);
  });

  it('sends the shown item when picking a Show option', async () => {
    const g = await inPub((body) => {
      if (body.showing) return reply('Strings gone. Shame.');
      return reply('', {
        options: [{ text: "Here's my broken guitar", show: g.content.items['broken-guitar']!.name }, { text: 'Nice pub.' }],
      });
    });
    const brokenGuitar = g.content.items['broken-guitar']!.name;
    await g.clickHotspot('bartender');
    const panel = g.conversation()!;
    const showBtn = [...panel.querySelectorAll('button')].find((b) => b.textContent?.includes("Here's my broken guitar"));
    expect(showBtn?.textContent).toContain(`(Show: ${brokenGuitar})`);
    await g.pickChoice("Here's my broken guitar");
    expect(panel.textContent).toContain('Strings gone. Shame.');
    expect(g.turns.map((t) => ({ reply: t.reply, ...(t.showing !== undefined && { showing: t.showing }) }))).toEqual([
      { reply: null },
      { reply: "Here's my broken guitar", showing: brokenGuitar },
    ]);
  });

  it('ends the conversation without another turn when picking a Leave option', async () => {
    const g = await inPub(() =>
      reply('', {
        options: [{ text: "OK, I'm going to go write my own song", leave: true }, { text: 'Nice pub.' }],
      }),
    );
    await g.clickHotspot('bartender');
    const panel = g.conversation()!;
    const goodbye = [...panel.querySelectorAll('button')].find((b) => b.textContent?.includes('write my own song'));
    expect(goodbye?.textContent).toContain('(Leave)');
    await g.pickChoice('write my own song');
    expect(g.conversation()).toBeNull();
    expect(g.container.dataset.say).toBe("OK, I'm going to go write my own song");
    expect(g.turns.map((t) => t.reply)).toEqual([null]);
  });

  it('submits a typed reply from the textbox', async () => {
    const g = await inPub((body) => reply(body.reply ? 'A kazoo. Bold.' : ''));
    await g.clickHotspot('bartender');
    await g.typeReply('I play the kazoo.');
    const panel = g.conversation()!;
    expect(panel.textContent).toContain('I play the kazoo.');
    expect(panel.textContent).toContain('A kazoo. Bold.');
    expect(g.turns.map((t) => t.reply)).toEqual([null, 'I play the kazoo.']);
  });

  it('plays the beetroot cop written chat without calling the AI', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'coach-station',
        act: '1',
        goals: ['arrival'],
        addedGoals: ['become-star'],
        flags: { arrived: true },
        inventory: { items: ['broken-guitar'], pickedUp: [] },
      },
      onTurn: () => reply('Move along.'),
    });
    current = g;
    await g.clickHotspot('cop');
    expect(g.conversation()?.getAttribute('aria-label')).toMatch(/cop/i);
    const copNodeText = (id: string) => {
      const n = g.content.conversations!['cop-act1']!.nodes[id]!;
      return n.type === 'line' ? n.text : '';
    };
    await g.pickNode('cop-act1', 'crows-pub-up-the-road', 'start');
    expect(g.conversation()?.textContent).toContain(copNodeText('crows-pub-up-the-road'));
    // Without a map he says where to get one, and the chat is over.
    const said: string[] = [];
    g.session.subscribe((event) => {
      if (event.type === 'said') said.push(event.line);
    });
    await g.pickNode('cop-act1', 'if-has-map', 'crows-ask-all-or-the-way');
    expect(said).toContain(copNodeText('no-map-maps-by-the-exit'));
    expect(g.conversation()).toBeNull();
    expect(g.session.state.flags['crows-marked']).toBeUndefined();
    // Asked again, he is still there to talk to, and the cat can leave.
    await g.clickHotspot('cop');
    expect(g.conversation()).not.toBeNull();
    await g.pickNode('cop-act1', null, 'start');
    expect(g.conversation()).toBeNull();
    expect(g.turns).toHaveLength(0);
  });

  it('sends accurate game state, inventory, and sheet plan in AI turns', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'coach-station',
        act: '1',
        goals: ['arrival'],
        addedGoals: ['become-star'],
        flags: { arrived: true, coach: 'gone' },
        inventory: { items: ['broken-guitar'], pickedUp: [] },
      },
      onTurn: () => reply('Simply the best coach stop in town.'),
    });
    current = g;
    await g.clickHotspot('tina-turnip');
    expect(g.conversation()?.textContent).toContain('Simply the best');
    await g.pickChoice('Leave');
    await g.clickHotspot('map-stand');
    expect(g.session.state.inventory.carried).toContain('map');
    await g.clickHotspot('tina-turnip');
    expect(g.turns).toHaveLength(2);
    const plan = { situation: [partId(tinaSheet.situation[0]!.when as never)], briefs: [] };
    expect(g.turns[0]).toMatchObject({
      character: 'tina-turnip',
      reply: null,
      carrying: ['broken-guitar'],
      state: {
        act: '1',
        carrying: ['broken-guitar'],
        picked_up: [],
        plan,
      },
    });
    expect(g.turns[1]).toMatchObject({
      character: 'tina-turnip',
      reply: null,
      carrying: ['broken-guitar', 'map'],
      state: {
        act: '1',
        carrying: ['broken-guitar', 'map'],
        picked_up: ['map'],
        fired: [],
        plan,
        story: {
          carrying: [g.content.items['broken-guitar']!.name, g.content.items['map']!.name],
        },
      },
    });
    expect((g.turns[1]!.state as { flags: Record<string, unknown> }).flags).not.toHaveProperty('crows-marked');
  });

  it('plays all three crows written chats in the pub', async () => {
    const g = await inPub();
    for (const [hotspot, conv, nexts, answerNode, leaveNode] of [
      ['sheryl-caw', 'sheryl-caw-act1', ['rules-you-ask-us', 'why-foment-the-arts'], 'rules-all-three-say-yes', 'start'],
      ['second-crow', 'second-crow-act1', ['needs-working-guitar'], 'needs-original-song', 'ask-sheryl-or-radio'],
      ['third-crow', 'third-crow-act1', ['recap-guitar'], 'recap-approval', 'start'],
    ] as const) {
      await g.clickHotspot(hotspot);
      expect(g.conversation()).not.toBeNull();
      await g.pickNodes(conv, nexts);
      const n = g.content.conversations![conv]!.nodes[answerNode]!;
      expect(g.conversation()?.textContent).toContain(n.type === 'line' ? n.text : '');
      await g.pickNode(conv, null, leaveNode);
      expect(g.conversation()).toBeNull();
    }
  });

  it.each([
    ['bartender unavailable', "Busy night, kid. Show me what you've got, or come back later."],
    ['AI unavailable', 'Sorry, kid, my head is somewhere else tonight.'],
    ['limit reached', "That's enough chat for tonight, kid."],
  ])('handles ended conversation (%s), hides textbox, and restores room control on Leave', async (_label, canned) => {
    const g = await inPub(() => reply(canned, { options: [], ended: true }));
    await g.clickHotspot('bartender');
    const panel = g.conversation()!;
    expect(panel.textContent).toContain(canned);
    const form = panel.querySelector('form');
    expect(form === null || form.hidden).toBe(true);
    await g.pickChoice('Leave');
    expect(g.conversation()).toBeNull();
    await g.clickHotspot('fame');
    await g.skipCue();
    expect(g.renderer.calls.some((c) => c.method === 'setZoom' && c.hotspot === 'fame')).toBe(true);
  });
});
