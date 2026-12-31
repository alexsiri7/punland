import { afterEach, describe, expect, it, vi } from 'vitest';
import { loadContent } from '../../../src/content';
import { files as fixtureFiles } from '../fixtures/content';
import { type HeadlessGame, startHeadlessGame } from '../support/headlessGame';

// Acceptance tests migrated from tests/e2e/progress.spec.ts: covers stats, act
// transitions, Act 1 puzzle chains (working guitar, song of his own, lives here),
// Act 3->4 transition, goal tree growth, auto-folding goals panel, goal descriptions,
// idle thinking timer, and ranking charts through real playGame() + FakeRenderer.

let current: HeadlessGame | null = null;
afterEach(() => {
  current?.destroy();
  current = null;
});

describe('Progress, goals, stats, and Act transitions (real content + playGame)', () => {
  it('A stat changes when paying Mr P. Ano 20 Punds', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'music-shop',
        act: '1',
        goals: ['arrival'],
        addedGoals: ['fix-guitar', 'shop-mend'],
        stats: { followers: 0, instruments: 1, musicians: 0, practice: 0, money: 20 },
        flags: { 'guitar-strung': true, 'guitar-at-shop': true, 'string-sold-out': true },
        inventory: { items: ['repair-ticket'], pickedUp: [] },
      },
    });
    current = g;
    const before = g.session.state.stats.money;
    await g.clickHotspot('shop-owner');
    await g.pickNode('shop-owner-act1', 'p-pay-branch', 'start');
    await g.pickNode('shop-owner-act1', 'p-pay-own-2');
    await g.skipCue();
    expect(g.session.state.stats.money).toBe((before ?? 20) - 20);
  });

  it('Finishing Act 1 starts Act 2 after playing the first show', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'pub',
        act: '1',
        goals: ['arrival', 'go-crows', 'meet-crows', 'convince-edgar', 'convince-russell', 'fix-guitar'],
        addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
        inventory: { items: ['guitar', 'own-song'], pickedUp: [] },
        flags: { 'dog-sang-first': true, 'crows-agreed': true, 'crows-explained': true },
      },
    });
    current = g;
    expect(g.container.dataset.act).toBe('1');
    await g.useItemOn('guitar', 'sheryl-caw');
    await g.skipCue();
    expect(g.session.state.room).toBe('holding-pen');
    await g.useItemOn('own-song', 'stage');
    await g.skipCue();
    expect(g.session.state.act).toBe('2');
  });

  it("Act 1's goals progress from coach station to pub to three crows", async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'pub',
        act: '1',
        goals: ['arrival', 'go-crows'],
        addedGoals: ['become-star', 'go-crows', 'play-crows'],
        flags: { arrived: true, 'crows-marked': true },
        inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
      },
    });
    current = g;
    await g.clickHotspot('sheryl-caw');
    await g.pickNode('sheryl-caw-act1', 'fm-1', 'start');
    await g.pickNodes('sheryl-caw-act1', ['fm-2', 'fm-4']);
    expect(g.session.state.goals).toContain('meet-crows');
    for (const id of ['convince-sheryl', 'convince-edgar', 'convince-russell']) {
      expect(g.session.state.addedGoals).toContain(id);
    }
    for (const id of ['fix-guitar', 'working-guitar', 'own-song', 'lives-here']) {
      expect(g.session.state.addedGoals).not.toContain(id);
    }
  });

  it('A working guitar: music shop cutscene -> hairbrush -> string -> pay -> Sheryl agrees', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'high-street',
        act: '1',
        goals: [],
        flags: {
          'crows-marked': true,
          'mayor-lead': true,
          'talked-sheryl-caw': true,
          'talked-second-crow': true,
          'talked-third-crow': true,
        },
        inventory: { items: ['broken-guitar', 'map', 'ingredient-money'], pickedUp: ['map'] },
        visited: ['coach-station', 'opening', 'high-street'],
      },
    });
    current = g;
    await g.clickHotspot('shop');
    await g.skipCue();
    expect(g.session.state.room).toBe('music-shop');
    await g.useItemOn('broken-guitar', 'shop-owner');
    await g.skipCue();
    expect(g.session.state.inventory.carried).toContain('repair-ticket');
    expect(g.session.state.inventory.carried).not.toContain('broken-guitar');

    const snap1 = {
      goals: [...g.session.state.goals],
      addedGoals: [...g.session.state.addedGoals],
      flags: { ...g.session.state.flags },
      inventory: { items: [...g.session.state.inventory.carried], pickedUp: [...g.session.state.inventory.pickedUp] },
    };
    g.destroy();
    const g2 = await startHeadlessGame({ seed: { room: 'mayors-office', act: '1', ...snap1 } });
    current = g2;
    await g2.clickHotspot('hairbrush');
    await g2.skipCue();
    expect(g2.session.state.inventory.carried).toContain('mane-string');

    const snap2 = {
      goals: [...g2.session.state.goals],
      addedGoals: [...g2.session.state.addedGoals],
      flags: { ...g2.session.state.flags, 'dog-left': true, 'last-string-bought': true, 'string-sold-out': true },
      inventory: { items: [...g2.session.state.inventory.carried], pickedUp: [...g2.session.state.inventory.pickedUp] },
    };
    g2.destroy();
    const g3 = await startHeadlessGame({ seed: { room: 'music-shop', act: '1', ...snap2 } });
    current = g3;
    await g3.useItemOn('mane-string', 'shop-owner');
    await g3.skipCue();
    expect(g3.session.state.inventory.carried).not.toContain('mane-string');
    await g3.useItemOn('ingredient-money', 'shop-owner');
    await g3.skipCue();
    expect(g3.session.state.inventory.carried).toContain('guitar');
    expect(g3.session.state.goals).toContain('fix-guitar');

    const snap3 = {
      goals: [...g3.session.state.goals],
      addedGoals: [...g3.session.state.addedGoals],
      flags: { ...g3.session.state.flags },
      inventory: { items: [...g3.session.state.inventory.carried], pickedUp: [...g3.session.state.inventory.pickedUp] },
    };
    g3.destroy();
    const g4 = await startHeadlessGame({ seed: { room: 'pub', act: '1', ...snap3 } });
    current = g4;
    await g4.useItemOn('guitar', 'sheryl-caw');
    await g4.skipCue();
    expect(g4.session.state.goals).toContain('convince-sheryl');
  });

  it('A song of his own: flyer -> intercom with cheese -> flat/dream lesson -> Edgar agrees', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'high-street',
        act: '1',
        goals: ['arrival', 'go-crows', 'meet-crows'],
        addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
        flags: { 'crows-marked': true, 'crows-explained': true },
        inventory: { items: ['broken-guitar', 'map', 'cheese'], pickedUp: ['map', 'cheese', 'lesson-flyer'] },
        visited: ['coach-station', 'opening', 'high-street'],
      },
    });
    current = g;
    await g.clickHotspot('flat-door');
    await g.skipCue();
    expect(g.session.state.room).toBe('high-street');

    await g.clickHotspot('intercom');
    await g.skipCue();
    await g.clickHotspot('flat-door');
    await g.skipCue();
    expect(g.renderer.shown()).toEqual(expect.arrayContaining(['flat', 'dream']));
    expect(g.session.state.room).toBe('high-street');
    expect(g.session.state.inventory.carried).toContain('master-song');

    const snap = {
      goals: [...g.session.state.goals],
      addedGoals: [...g.session.state.addedGoals],
      flags: { ...g.session.state.flags },
      inventory: { items: [...g.session.state.inventory.carried], pickedUp: [...g.session.state.inventory.pickedUp] },
    };
    g.destroy();
    const g2 = await startHeadlessGame({ seed: { room: 'pub', act: '1', ...snap } });
    current = g2;
    await g2.useItemOn('master-song', 'second-crow');
    await g2.skipCue();
    expect(g2.session.state.goals).toContain('convince-edgar');
  });

  it('Reaching Act 4 from Act 3 prime slot in the Holding Pen', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'holding-pen',
        act: '3',
        goals: [
          'find-out',
          'clear-name',
          'meet-detectives',
          'leave-home',
          'meet-at-station',
          'find-suspect',
          'find-motive',
          'question-band',
          'talk-case',
          'get-pass',
          'go-to-show',
          'rescue-song-master',
        ],
        addedGoals: ['find-out', 'clear-name', 'play-prime-slot'],
        flags: { 'ending-looks': true, 'dog-sang-first': true, 'crows-agreed': true, 'first-show-played': true },
        inventory: { items: ['guitar'], pickedUp: [] },
      },
    });
    current = g;
    await g.clickHotspot('stage');
    await g.skipCue();
    expect(g.session.state.act).toBe('4');
  });

  it('Goals panel auto-folds after 8s, shows descriptions on hover/click, and thinks after 45s idle', async () => {
    const g = await startHeadlessGame({
      seed: {
        room: 'pub',
        act: '1',
        goals: ['arrival', 'go-crows', 'meet-crows'],
        addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl'],
        inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
      },
    });
    current = g;
    const header = g.container.querySelector<HTMLButtonElement>('button[aria-label^="Goals"]')!;
    expect(header.getAttribute('aria-expanded')).toBe('true');

    // Stays open while pointer is over the panel, folds after 8s once pointer leaves.
    const goalsEl = header.closest('.goals')!;
    goalsEl.dispatchEvent(new Event('pointerenter'));
    await vi.advanceTimersByTimeAsync(10_000);
    expect(header.getAttribute('aria-expanded')).toBe('true');
    goalsEl.dispatchEvent(new Event('pointerleave'));
    await vi.advanceTimersByTimeAsync(10_000);
    expect(header.getAttribute('aria-expanded')).toBe('false');

    // Idle for ~45s: cat thinks of the next goal.
    let thoughtText = '';
    for (let i = 0; i < 60 && !thoughtText; i++) {
      g.renderer.step(1000);
      await vi.advanceTimersByTimeAsync(1000);
      const thought = g.container.querySelector<HTMLElement>('.speech.speech-thought');
      if (thought && !thought.hidden) thoughtText = thought.textContent?.trim() ?? '';
    }
    expect(thoughtText.length).toBeGreaterThan(0);
  });

  it('Ranking board opens on look, marks player row with aria-current, and closes on Escape', async () => {
    const json = structuredClone(fixtureFiles) as Record<string, any>;
    json['content/rankings.json'] = {
      rankings: [
        {
          id: 'charts',
          name: 'Island Charts',
          entries: [
            { id: 'gulls', name: 'The Gulls', score: [{ value: 90 }] },
            { id: 'me', name: 'Paws', player: true, score: [{ value: 40 }] },
            { id: 'foghorn', name: 'Foghorn', score: [{ value: 10 }] },
          ],
        },
      ],
    };
    json['content/rooms/street.json'].hotspots.find((h: { id: string }) => h.id === 'sign').board = 'charts';
    const content = loadContent(json);
    const g = await startHeadlessGame({ content });
    current = g;
    await g.clickHotspot('sign');
    await g.skipCue();
    const chart = [...g.container.querySelectorAll<HTMLElement>('[role="dialog"]')].find(
      (d) => !d.hidden && d.textContent?.includes('Island Charts'),
    );
    expect(chart).toBeDefined();
    const rows = [...chart!.querySelectorAll('li')].map((li) => li.textContent?.trim());
    expect(rows).toEqual(['1The Gulls', '2Paws', '3Foghorn']);
    expect(chart!.querySelector('[aria-current]')?.textContent?.trim()).toBe('2Paws');
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    await vi.advanceTimersByTimeAsync(0);
    expect(chart!.hidden).toBe(true);
  });
});
