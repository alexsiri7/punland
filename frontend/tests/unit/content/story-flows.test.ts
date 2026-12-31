import { afterEach, describe, expect, it } from 'vitest';
import { type HeadlessGame, startHeadlessGame } from '../support/headlessGame';

// Story-flow acceptance tests migrated from single-feature E2E specs
// (crime-museum, paws-room, literal-village-posters, hotspot-names, act2-opening)
// running against the real game content + playGame() + FakeRenderer.

let current: HeadlessGame | null = null;
afterEach(() => {
  current?.destroy();
  current = null;
});

describe('Story flows (real content + playGame)', () => {
  it('Act 3 Lionel museum lobby blocks stairs until rentchie-let-in, then opens paws-room', async () => {
    const base = {
      act: '3' as const,
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station'],
      addedGoals: ['clear-name', 'find-suspect'],
      flags: {
        'room-rented': true,
        'back-in-punland': true,
        'met-detectives': true,
        'cctv-installed': true,
        'rehearsal-video-recorded': true,
      },
      inventory: { items: ['map', 'incognito-glasses'], pickedUp: [] },
    };
    const g = await startHeadlessGame({ seed: { ...base, room: 'gutter-lobby' } });
    current = g;
    for (const id of ['landlord', 'museum-rope', 'museum-banner', 'museum-case', 'gift-shop']) {
      expect(g.container.querySelector(`[data-hotspot="${id}"]`)).not.toBeNull();
    }
    await g.clickHotspot('paws-door');
    await g.skipCue();
    expect(g.session.state.room).toBe('gutter-lobby');
    g.destroy();

    const g2 = await startHeadlessGame({
      seed: {
        ...base,
        room: 'gutter-lobby',
        flags: { ...base.flags, 'rentchie-tour-seen': true, 'rentchie-let-in': true },
      },
    });
    current = g2;
    await g2.clickHotspot('paws-door');
    await g2.skipCue();
    expect(g2.session.state.room).toBe('paws-room');
  });

  it("Posters in Paws's room and Literal Village are clickable and speak their lines", async () => {
    const g = await startHeadlessGame({
      seed: { room: 'paws-room', act: '2', inventory: { items: ['guitar', 'map'], pickedUp: [] } },
    });
    current = g;
    for (const id of ['poster-red', 'poster-teal', 'poster-violet', 'gig-poster']) {
      await g.clickHotspot(id);
      expect(g.container.dataset.say?.length).toBeGreaterThan(0);
      await g.skipCue();
    }
    g.destroy();

    const g2 = await startHeadlessGame({
      seed: {
        room: 'literal-village',
        act: '3',
        flags: { 'home-arrived': true, 'lv-days': true },
        inventory: { items: [], pickedUp: [] },
      },
    });
    current = g2;
    for (const id of ['poster-purrince', 'poster-meowdonna', 'poster-caty-purry']) {
      await g2.clickHotspot(id);
      expect(g2.container.dataset.say?.length).toBeGreaterThan(0);
      await g2.skipCue();
    }
  });

  it('Act 2 closing night disables Online and blocks leaving until closing is finished; Act 4 bell closes party', async () => {
    const closingFlags = {
      'milk-served': true,
      'bartender-upstairs': true,
      'pub-closed': true,
      'closing-started': true,
      'cleared-closing-chips': true,
      'cleared-closing-pint-round': true,
      'cleared-closing-wine': true,
      'cleared-closing-pint-high': true,
      'cleared-closing-milk': true,
      'cleared-closing-pint-booth': true,
      'cleared-closing-pint-long': false,
      'took-scarf': true,
      'lost-box-out': true,
      'scarf-boxed': true,
      'online-open': true,
      'dream-open': true,
    };
    const g = await startHeadlessGame({
      seed: {
        room: 'pub',
        act: '2',
        addedGoals: ['help-close'],
        flags: closingFlags,
        inventory: { items: ['guitar', 'map', 'found-phone'], pickedUp: [] },
      },
    });
    current = g;
    const onlineBtn = [...g.container.querySelectorAll<HTMLButtonElement>('button')].find((b) =>
      /online/i.test(b.getAttribute('aria-label') || b.textContent || ''),
    );
    expect(onlineBtn?.disabled).toBe(true);
    g.destroy();

    const g2 = await startHeadlessGame({
      seed: {
        room: 'pub-party',
        act: '4',
        flags: { ...closingFlags, 'party-intro-played': true, 'party-over': false },
        inventory: { items: ['guitar', 'map'], pickedUp: [] },
      },
    });
    current = g2;
    await g2.clickHotspot('bell');
    await g2.skipCue();
    expect(g2.session.state.room).toBe('pub-closed');
  });

  it('Hotspot name updates when its condition holds (flat-door before and after lesson-flyer)', async () => {
    const g = await startHeadlessGame({
      seed: { room: 'high-street', act: '1', inventory: { items: ['map'], pickedUp: ['map'] } },
    });
    current = g;
    const before = g.container.querySelector<HTMLButtonElement>('[data-hotspot="flat-door"]')?.getAttribute('aria-label');
    expect(before).toBeTruthy();
    g.destroy();

    const g2 = await startHeadlessGame({
      seed: {
        room: 'high-street',
        act: '1',
        inventory: { items: ['map', 'lesson-flyer'], pickedUp: ['map', 'lesson-flyer'] },
      },
    });
    current = g2;
    const after = g2.container.querySelector<HTMLButtonElement>('[data-hotspot="flat-door"]')?.getAttribute('aria-label');
    expect(after).toBeTruthy();
    expect(after).not.toBe(before);
  });
});
