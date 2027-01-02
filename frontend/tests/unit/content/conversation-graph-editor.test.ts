// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest';
import { type Conversation, newGame } from '../../../src/domain';
import { apply, offlineConversationId } from '../../../src/rules';
import { loadContent } from '../../../src/content';
import {
  addChoiceOption,
  addLineAfter,
  buildConversationGraph,
  cloneConversation,
  deleteChoiceOption,
  deleteNode,
  renameNodeId,
  reorderCardLine,
  serializeConversationForAnnie,
  toggleLineSpeaker,
} from '../../../src/presentation/ui/conversationGraph';
import { openConversationGraphEditor } from '../../../src/presentation/ui/conversationGraphEditor';
import { saveConversationToAnnie } from '../../../src/app/chatEdits';
import { conditionPicker, giftPicker } from '../../../src/app/chatConditions';

const content = loadContent();

describe('conversationGraph: Beat-Card grouping, loops, and mutations', () => {
  it('groups cop-act1 linear chains into compact Beat-Cards and flags loops back to start', () => {
    const conv = content.conversations['cop-act1']!;
    const state = newGame(content);
    // What was played: the first reply of the chat, whatever its words.
    const start = conv.nodes['start'];
    const reply = start?.type === 'choice' ? start.options[0]!.text : '';
    const { cards, edges } = buildConversationGraph(conv, content, state, new Set([reply]));

    // Linear chains in cop-act1 collapse into fewer Beat-Cards than raw nodes.
    expect(Object.keys(conv.nodes).length).toBeGreaterThan(20);
    expect(cards.length).toBeLessThan(Object.keys(conv.nodes).length);

    // Loop-back wires to `start` are flagged with isLoop: true.
    expect(edges.some((e) => e.toCard === 'start' && e.isLoop)).toBe(true);
    // Played path is flagged.
    expect(edges.some((e) => e.played)).toBe(true);

    // Reachability filter hides unreachable stages (e.g. bartender-offline has many acts/stages).
    const bartenderConv = content.conversations['bartender-offline']!;
    const filtered = buildConversationGraph(bartenderConv, content, state, new Set(), new Set(), { reachableOnly: true });
    expect(filtered.cards.length).toBeGreaterThan(0);
    expect(filtered.cards.length).toBeLessThan(filtered.totalCards);
  });

  it('supports deleting an option (Fair enough.), adding an option, inserting/deleting lines, and Annie serialization', () => {
    const draft = cloneConversation(content.conversations['cop-act1']!);
    const starC2 = draft.nodes['star-ask-come-back-brighter'];
    expect(starC2?.type).toBe('choice');
    if (starC2?.type !== 'choice') return;

    const fairIdx = starC2.options.findIndex((o) => o.text === 'Fair enough.');
    expect(fairIdx).toBeGreaterThanOrEqual(0);
    expect(deleteChoiceOption(draft, 'star-ask-come-back-brighter', fairIdx)).toBe(true);
    expect(starC2.options.some((o) => o.text === 'Fair enough.')).toBe(false);

    const added = addChoiceOption(draft, 'star-ask-come-back-brighter', 'Tell me about the cactus.', '__new__');
    expect(added?.createdNodeId).toBeTruthy();
    expect(starC2.options.some((o) => o.text === 'Tell me about the cactus.')).toBe(true);

    const insertedId = addLineAfter(draft, added!.createdNodeId!, 'player', 'Wait, a cactus?');
    expect(insertedId).toBeTruthy();
    toggleLineSpeaker(draft, insertedId!);
    expect((draft.nodes[insertedId!] as { speaker?: string }).speaker).toBe('cop');
    expect(deleteNode(draft, insertedId!)).toBe(true);
    expect(draft.nodes[insertedId!]).toBeUndefined();

    const payload = serializeConversationForAnnie(draft);
    expect(Array.isArray(payload.nodes)).toBe(true);
    expect(payload.id).toBe('cop-act1');

    // Renaming a node id rewires references throughout the conversation
    expect(renameNodeId(draft, 'crows-pub-up-the-road', 'pub-directions')).toBe('pub-directions');
    expect(draft.nodes['crows-pub-up-the-road']).toBeUndefined();
    expect(draft.nodes['pub-directions']?.id).toBe('pub-directions');
    const startNode = draft.nodes['start'];
    if (startNode?.type === 'choice') {
      expect(startNode.options.some((o) => o.next === 'pub-directions')).toBe(true);
    }

    // Reordering lines inside a multi-line Beat-Card (from a branch's else arm)
    const branchNode = Object.values(draft.nodes).find((n) => n.type === 'branch' && n.else !== null) as
      | { id: string; else: string | null }
      | undefined;
    expect(branchNode).toBeDefined();
    const noMapChain: string[] = [];
    let cur: string | null = branchNode!.else;
    while (cur && draft.nodes[cur]?.type === 'line' && noMapChain.length < 5) {
      noMapChain.push(cur);
      cur = (draft.nodes[cur] as { next: string | null }).next;
    }
    expect(noMapChain.length).toBeGreaterThanOrEqual(3);
    const [firstId, secondId, thirdId] = noMapChain;
    const newHead = reorderCardLine(draft, noMapChain, secondId!, firstId!, 'before');
    expect(newHead).toBe(secondId);
    expect((draft.nodes[secondId!] as { next?: string | null }).next).toBe(firstId);
    expect((draft.nodes[firstId!] as { next?: string | null }).next).toBe(thirdId);
    // Incoming branch arm now points to the new head
    expect((draft.nodes[branchNode!.id] as { else?: string | null }).else).toBe(secondId);
  });
});

describe('openConversationGraphEditor UI', () => {
  it('starts collapsed, supports renaming cards, bottom inspector editing, deleting/adding options, and save+replay', async () => {
    const host = document.createElement('div');
    document.body.append(host);
    const conv = content.conversations['cop-act1']!;
    const state = newGame(content);
    let savedConv: Conversation | null = null;
    const replay = vi.fn();

    const handle = openConversationGraphEditor(document, host, {
      title: 'Beet cop',
      content,
      state,
      conversation: conv,
      playedLines: ["That'll be it."],
      conditionPicker: conditionPicker(content, state),
      effectPicker: giftPicker(content).story,
      name: (by) => (by === 'player' ? content.protagonist.name : by),
      save: async (updated) => {
        savedConv = updated;
        return null;
      },
      replay,
    });

    // Cards start collapsed (no .conv-card-body rendered yet)
    expect(host.querySelectorAll('.conv-card.collapsed').length).toBeGreaterThan(0);
    expect(host.querySelectorAll('.conv-card-body').length).toBe(0);

    // Expand all cards
    const expandAll = [...host.querySelectorAll<HTMLButtonElement>('.conv-graph-btn')].find((b) => b.textContent === 'Expand all')!;
    expandAll.click();
    expect(host.querySelectorAll('.conv-card.expanded').length).toBeGreaterThan(0);

    // Click an option to open the bottom inspector and test "Open →" jumping to the target card
    const fairRow = host.querySelector<HTMLElement>('[data-opt-key="star-ask-come-back-brighter:1"]')!;
    expect(fairRow).not.toBeNull();
    fairRow.click();
    const insp = host.querySelector<HTMLElement>('.conv-inspector')!;
    expect(insp.hidden).toBe(false);
    expect(insp.querySelector<HTMLTextAreaElement>('textarea')?.value).toBe('Fair enough.');
    const openTargetBtn = insp.querySelector<HTMLButtonElement>('.conv-jump-btn')!;
    expect(openTargetBtn.disabled).toBe(false);
    openTargetBtn.click();
    // "Fair enough." goes to `start`, so jumping opens & selects `start`
    expect(insp.querySelector('.conv-insp-title')?.textContent).toContain('start');

    // Delete "Fair enough."
    const delBtn = host.querySelector<HTMLButtonElement>('button[aria-label=\'Delete option "Fair enough."\']');
    expect(delBtn).not.toBeNull();
    delBtn!.click();
    expect(host.querySelector('button[aria-label=\'Delete option "Fair enough."\']')).toBeNull();

    // Add a new option
    const addBtns = [...host.querySelectorAll<HTMLButtonElement>('.conv-add-opt')];
    expect(addBtns.length).toBeGreaterThan(0);
    addBtns[0]!.click();

    // Click a line and add a new effect (goal / learned fact / flag / item) via the bottom inspector
    const star2Row = host.querySelector<HTMLElement>('[data-line-id="star-thatll-be-it"]')!;
    expect(star2Row).not.toBeNull();
    star2Row.click();
    const addFxBtn = [...host.querySelectorAll<HTMLButtonElement>('.conv-inspector .conv-add-opt')].find((b) =>
      b.textContent?.includes('Add effect'),
    )!;
    expect(addFxBtn).toBeTruthy();
    addFxBtn.click();
    expect(host.querySelectorAll('.conv-inspector select[aria-label="Effect kind"]').length).toBeGreaterThan(0);

    // Change a line's speaker to another character via the bottom inspector speaker dropdown
    const spSelect = host.querySelector<HTMLSelectElement>('.conv-inspector select[aria-label="Line speaker"]')!;
    expect(spSelect).not.toBeNull();
    spSelect.value = 'sheryl-caw';
    spSelect.dispatchEvent(new Event('change'));
    expect(host.querySelector<HTMLSelectElement>('.conv-inspector select[aria-label="Line speaker"]')?.value).toBe('sheryl-caw');

    // Delete a card directly from its header button
    const delCardBtn = host.querySelector<HTMLButtonElement>('button[aria-label="Delete card star-here-till-six"]');
    expect(delCardBtn).not.toBeNull();
    delCardBtn!.click();
    expect(host.querySelector('button[aria-label="Delete card star-here-till-six"]')).toBeNull();

    // Toggle "Ask once (can't say again)" on an option in star-ask-come-back-brighter
    const firstOpt = host.querySelector<HTMLElement>('[data-opt-key="star-ask-come-back-brighter:0"]')!;
    expect(firstOpt).not.toBeNull();
    firstOpt.click();
    const onceCb = host.querySelector<HTMLInputElement>('.conv-inspector input[aria-label="Ask once (can\'t say again)"]')!;
    expect(onceCb).not.toBeNull();
    expect(onceCb.checked).toBe(false);
    onceCb.checked = true;
    onceCb.dispatchEvent(new Event('change'));
    expect(host.querySelector('[data-opt-key="star-ask-come-back-brighter:0"] .conv-tag.gold')?.textContent).toBe('once');

    // Switch to Outline and back to Graph
    const outlineBtn = [...host.querySelectorAll<HTMLButtonElement>('.conv-graph-seg-btn')].find((b) => b.textContent === 'Outline')!;
    outlineBtn.click();
    expect(host.querySelector<HTMLElement>('.conv-graph-outline')?.hidden).toBe(false);

    // Save & Replay
    const saveReplay = [...host.querySelectorAll<HTMLButtonElement>('.conv-graph-btn')].find((b) => b.textContent === 'Save & Replay')!;
    saveReplay.click();
    await vi.waitFor(() => expect(savedConv).not.toBeNull());

    const savedStarC2 = savedConv!.nodes['star-ask-come-back-brighter'];
    expect(savedStarC2?.type).toBe('choice');
    if (savedStarC2?.type === 'choice') {
      expect(savedStarC2.options.some((o) => o.text === 'Fair enough.')).toBe(false);
      expect(savedStarC2.options[0]?.once).toBe(true);
    }
    expect(replay).toHaveBeenCalledTimes(1);

    handle.close();
    host.remove();
  });

  it('shows the recent conversation in a sidebar, opens clicked nodes, and syncs edited text live', () => {
    const host = document.createElement('div');
    document.body.append(host);
    const conv = content.conversations['cop-act1']!;
    const lineNode = Object.values(conv.nodes).find((n) => n.type === 'line') as Extract<
      (typeof conv.nodes)[string],
      { type: 'line' }
    >;
    const choiceNode = Object.values(conv.nodes).find((n) => n.type === 'choice' && n.options.length > 0) as Extract<
      (typeof conv.nodes)[string],
      { type: 'choice' }
    >;
    const optText = choiceNode.options[0]!.text;

    const handle = openConversationGraphEditor(document, host, {
      title: 'Beet cop',
      content,
      state: newGame(content),
      conversation: conv,
      playedTranscript: [
        { by: lineNode.speaker, text: lineNode.text },
        { by: 'player', text: optText },
      ],
      name: (by) => (by === 'player' ? 'Paws Anka' : 'Beet cop'),
      save: async () => null,
    });

    const sidebar = host.querySelector<HTMLElement>('.conv-transcript-sidebar')!;
    expect(sidebar.hidden).toBe(false);
    const items = [...sidebar.querySelectorAll<HTMLButtonElement>('.conv-tr-item')];
    expect(items).toHaveLength(2);

    // Click the first transcript line -> opens that line node in the bottom inspector
    items[0]!.click();
    const lineTa = host.querySelector<HTMLTextAreaElement>('.conv-inspector textarea[aria-label="Selected line text"]')!;
    expect(lineTa).not.toBeNull();
    expect(lineTa.value).toBe(lineNode.text);

    // Edit the line text -> sidebar text updates immediately
    lineTa.value = 'Updated cop line!';
    lineTa.dispatchEvent(new Event('input'));
    expect(sidebar.querySelectorAll('.conv-tr-text')[0]?.textContent).toBe('Updated cop line!');

    // Set gesture and mood on the selected line -> tags appear on the line row
    const gSel = host.querySelector<HTMLSelectElement>('.conv-inspector select[aria-label="Line gesture"]')!;
    expect(gSel).not.toBeNull();
    gSel.value = 'headshake';
    gSel.dispatchEvent(new Event('change'));
    const mSel = host.querySelector<HTMLSelectElement>('.conv-inspector select[aria-label="Line mood"]')!;
    expect(mSel).not.toBeNull();
    mSel.value = 'smug';
    mSel.dispatchEvent(new Event('change'));
    const lineTags = [...host.querySelectorAll(`[data-line-id="${lineNode.id}"] .conv-tag.muted`)].map((t) => t.textContent);
    expect(lineTags).toContain('headshake');
    expect(lineTags).toContain('smug');

    // Deleting the last option of a choice node is prevented so validation can never break
    const singleChoice = cloneConversation(conv);
    const firstChoice = Object.values(singleChoice.nodes).find((n) => n.type === 'choice')!;
    if (firstChoice.type === 'choice') {
      while (firstChoice.options.length > 1) {
        expect(deleteChoiceOption(singleChoice, firstChoice.id, 0)).toBe(true);
      }
      expect(deleteChoiceOption(singleChoice, firstChoice.id, 0)).toBe(false);
      expect(firstChoice.options).toHaveLength(1);
    }

    // Click the second transcript line (a choice option) -> opens that option in the bottom inspector
    sidebar.querySelectorAll<HTMLButtonElement>('.conv-tr-item')[1]!.click();
    const optTa = host.querySelector<HTMLTextAreaElement>('.conv-inspector textarea[aria-label="Selected option text"]')!;
    expect(optTa).not.toBeNull();
    expect(optTa.value).toBe(optText);

    // Edit the option text -> sidebar text updates immediately
    optTa.value = 'Updated player option!';
    optTa.dispatchEvent(new Event('input'));
    expect(sidebar.querySelectorAll('.conv-tr-text')[1]?.textContent).toBe('Updated player option!');

    handle.close();
    host.remove();
  });

  it('lets external intro/room lines in the transcript sidebar be edited and saved via saveExternalLine', async () => {
    const host = document.createElement('div');
    document.body.append(host);
    const conv = content.conversations['cop-act1']!;
    const savedExt: [string, string][] = [];

    const handle = openConversationGraphEditor(document, host, {
      title: 'Beet cop',
      content,
      state: newGame(content),
      conversation: conv,
      playedTranscript: [{ by: 'cop', text: 'Look at you, kid. Top of the board downstairs.' }],
      name: (by) => (by === 'player' ? 'Paws Anka' : 'Beet cop'),
      save: async () => null,
      saveExternalLine: async (was, text) => {
        savedExt.push([was, text]);
        return null;
      },
    });

    const extBtn = host.querySelector<HTMLButtonElement>('.conv-transcript-sidebar .conv-tr-item')!;
    expect(extBtn.disabled).toBe(false);
    extBtn.click();

    const ta = host.querySelector<HTMLTextAreaElement>('.conv-inspector textarea[aria-label="Selected external line text"]')!;
    expect(ta).not.toBeNull();
    ta.value = 'Look at you, star. Top of the board!';
    ta.dispatchEvent(new Event('input'));
    expect(host.querySelector('.conv-tr-text')?.textContent).toBe('Look at you, star. Top of the board!');

    const saveBtn = [...host.querySelectorAll<HTMLButtonElement>('.conv-graph-btn')].find((b) => b.textContent === 'Save to Annie')!;
    saveBtn.click();
    await vi.waitFor(() => expect(savedExt).toHaveLength(1));
    expect(savedExt[0]).toEqual([
      'Look at you, kid. Top of the board downstairs.',
      'Look at you, star. Top of the board!',
    ]);

    handle.close();
    host.remove();
  });

  it('saveConversationToAnnie sends PUT /api/projects/{id}/game/objects/conversation/{convId}', async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ ok: true }), { status: 200 }));
    const err = await saveConversationToAnnie(
      { project: 'p1', token: 'annie_pat_testtoken1234567890' },
      content.conversations['cop-act1']!,
      fetchMock as unknown as typeof fetch,
    );
    expect(err).toBeNull();
    expect(fetchMock).toHaveBeenCalledWith(
      'https://annie.interstellarai.net/api/projects/p1/game/objects/conversation/cop-act1',
      expect.objectContaining({ method: 'PUT' }),
    );
  });
});

describe('Offline mode routes talk effects to migrated <character>-offline trees', () => {
  it('resolves bartender-offline and plays it via converse when offline=true', () => {
    expect(offlineConversationId(content, 'bartender')).toBe('bartender-offline');
    const pub = content.rooms['pub' as never]!;
    const bartender = pub.hotspots.find((h) => h.id === 'bartender')!;
    const near = bartender.walkTo ?? ('at' in bartender.target ? bartender.target.at : pub.start);
    const pubState = { ...newGame(content), room: 'pub' as never, act: '2' as never, at: near };

    // Step offline activation (including ticking past any walk/opening line until choices appear)
    let off = apply(content, pubState, { type: 'activate', hotspot: 'bartender' }, { offline: true });
    for (let i = 0; i < 40 && !off.state.choosing; i++) {
      off = apply(content, off.state, { type: 'tick', dtMs: 500 }, { offline: true });
    }
    expect(off.state.choosing?.conversation).toBe('bartender-offline');

    // Online mode still opens improvised talk (`talking: 'bartender'`)
    let online = apply(content, pubState, { type: 'activate', hotspot: 'bartender' }, { offline: false });
    for (let i = 0; i < 40 && !online.state.talking; i++) {
      online = apply(content, online.state, { type: 'tick', dtMs: 500 }, { offline: false });
    }
    expect(online.state.talking).toBe('bartender');
  });
});
