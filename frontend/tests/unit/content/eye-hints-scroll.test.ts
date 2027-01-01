import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import {
  type CharacterId,
  COP_EYE_BLINK_MS,
  type GameState,
  hintTargetOf,
  newGame,
  nextHintOf,
  type Rect,
  spreadOf,
  thoughtOf,
} from '../../../src/domain';
import { mountUi } from '../../../src/presentation/ui';
import { REVEAL_MS } from '../../../src/presentation/ui/reveal';
import { goalIn } from './files';

const realContent = loadContent();
/** The goal `id` as the cat first thinks of it: "I should find the way...". */
const thoughtOfGoal = (id: string) => {
  const { name } = goalIn(realContent, id);
  return `I should ${name[0]!.toLowerCase()}${name.slice(1)}.`;
};

describe('Eye-triggered hints, persistent target blinking, and wide-room scroll cues', () => {
  let container: HTMLElement;

  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
    container = document.createElement('div');
    document.body.append(container);
  });

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  function mountReal({
    state,
    boundsOf,
    pan = { left: false, right: false },
  }: {
    state: GameState;
    boundsOf?: (id: string) => Rect | null;
    pan?: { left: boolean; right: boolean };
  }) {
    const panState = { ...pan };
    const game = new GameSession(realContent, state, { save: async () => {} });
    const canvas = document.createElement('canvas');
    const frames: Array<(dtMs: number) => void> = [];
    const defaultBounds = (id: string): Rect | null => {
      if (id === 'map-stand') return { x: 420, y: 310, width: 60, height: 90 };
      if (id === 'cop') return { x: 760, y: 260, width: 70, height: 140 };
      if (id === 'road') return { x: 1080, y: 280, width: 100, height: 140 };
      return { x: 520, y: 300, width: 60, height: 80 };
    };
    const renderer = {
      picksHotspots: true,
      canvas: () => canvas,
      onResize: () => () => {},
      frame: (cb: (dtMs: number) => void) => {
        frames.push(cb);
        return () => {};
      },
      hotspotBounds: boundsOf ?? defaultBounds,
      anchor: () => ({ x: 560, y: 300 }),
      panned: () => false,
      panRoom: () => ({ ...panState }),
    };
    const ui = mountUi(
      container,
      game,
      renderer,
      { hover: () => {}, left: () => {} },
      { turn: async () => null },
    );
    ui.shown();
    const eye = container.querySelector<HTMLButtonElement>('.reveal-toggle')!;
    const revealLayer = container.querySelector<HTMLElement>('.hotspot-reveal')!;
    const beaconLayer = container.querySelector<HTMLElement>('.hint-beacon-layer')!;
    const beacon = container.querySelector<HTMLElement>('.hint-beacon')!;
    const leftChevron = container.querySelector<HTMLButtonElement>('.scroll-hint-left')!;
    const rightChevron = container.querySelector<HTMLButtonElement>('.scroll-hint-right')!;
    const frame = () => frames.forEach((cb) => cb(16));
    return {
      game,
      ui,
      eye,
      revealLayer,
      beaconLayer,
      beacon,
      leftChevron,
      rightChevron,
      panState,
      frame,
    };
  }

  it('blinks the Eye 1s after talking to the beet cop, says "Let\'s get the map." on press, and leaves only map-stand blinking', () => {
    const base = newGame(realContent);
    const state: GameState = {
      ...base,
      act: 'crows',
      room: 'coach-station',
      at: { ...realContent.rooms['coach-station']!.start },
      known: ['crows-named'],
      talking: 'cop',
      inventory: { carried: ['broken-guitar'], pickedUp: [] },
    };
    const { game, eye, revealLayer, beaconLayer, beacon, frame } = mountReal({ state });
    const thoughts: string[] = [];
    game.subscribe((e) => {
      if (e.type === 'said' && e.thought) thoughts.push(e.line);
    });

    // Leave the beet cop conversation.
    game.dispatch({ type: 'leave' });
    frame();
    expect(eye.classList.contains('hint-blink')).toBe(false);

    // Wait just under 1 second: not blinking yet.
    vi.advanceTimersByTime(COP_EYE_BLINK_MS - 50);
    expect(eye.classList.contains('hint-blink')).toBe(false);

    // At 1 second: the Eye starts blinking!
    vi.advanceTimersByTime(50);
    expect(eye.classList.contains('hint-blink')).toBe(true);

    // Press the Eye: stops blinking the Eye, says "Let's get the map.", reveals all hotspots.
    eye.click();
    expect(eye.classList.contains('hint-blink')).toBe(false);
    expect(thoughts).toEqual(["Let's get the map."]);
    expect(revealLayer.hidden).toBe(false);

    // After REVEAL_MS, the full reveal fades, and ONLY map-stand remains blinking via the beacon!
    vi.advanceTimersByTime(REVEAL_MS);
    expect(revealLayer.hidden).toBe(true);
    expect(beaconLayer.hidden).toBe(false);
    expect(beacon.dataset.hotspot).toBe('map-stand');
    expect(beacon.classList.contains('hint-blink')).toBe(true);

    // Picking up the map clears the blinking beacon.
    game.dispatch({ type: 'activate', hotspot: 'map-stand', run: true });
    while (game.state.walk || game.state.cue) {
      game.dispatch({ type: 'tick', dtMs: 100 });
    }
    frame();
    expect(game.state.inventory.carried).toContain('map');
    expect(beaconLayer.hidden).toBe(true);
  });

  it('blinks the Eye AND a target (hotspot, Town Map, World, or Bag) on idle hints and Eye presses', () => {
    const base = newGame(realContent);

    // 1. After getting the map in coach-station, hintTargetOf points to the beet cop (to mark the map).
    const withMap: GameState = {
      ...base,
      act: 'crows',
      room: 'coach-station',
      known: ['crows-named'],
      inventory: { carried: ['broken-guitar', 'map'], pickedUp: ['map'] },
    };
    expect(hintTargetOf(realContent, withMap)).toEqual({ kind: 'hotspot', id: 'cop' });
    expect(thoughtOf(realContent, withMap, 0)).toBe(thoughtOfGoal('reach-crows'));

    // 2. When the Dream world is unlocked and Paws needs own-song for first-show, hintTargetOf points to dream world!
    const needDream: GameState = {
      ...base,
      act: '1',
      room: 'bathroom',
      flags: { ...base.flags, 'crows-agreed': true, 'dog-sang-first': true, 'dream-open': true },
      goals: ['arrival', 'go-crows', 'play-crows', 'meet-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'first-show'],
      inventory: { carried: ['guitar', 'map'], pickedUp: ['map'] },
    };
    expect(hintTargetOf(realContent, needDream)).toEqual({ kind: 'world', id: 'dream' });

    // 3. In the Mayor's office with new-string open, hintTargetOf points straight to the hairbrush!
    const inMayors: GameState = {
      ...base,
      act: '1',
      room: 'mayors-office',
      flags: { ...base.flags, 'string-sold-out': true, 'guitar-at-shop': true },
      goals: ['arrival', 'go-crows', 'meet-crows'],
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'fix-guitar', 'shop-mend', 'new-string'],
      inventory: { carried: ['repair-ticket', 'map'], pickedUp: ['map'] },
    };
    expect(hintTargetOf(realContent, inMayors)).toEqual({ kind: 'hotspot', id: 'hairbrush' });

    // 4. When an automatic idle thought fires, BOTH the Eye button AND the resolved control blink!
    const { game, eye, frame } = mountReal({ state: needDream });
    game.dispatch({ type: 'think', n: 0 });
    frame();
    expect(eye.classList.contains('hint-blink')).toBe(true);
    const dreamBtn = container.querySelector<HTMLElement>('.worlds button[data-world="dream"]');
    expect(dreamBtn?.classList.contains('hint-blink')).toBe(true);
  });

  it('shows clickable side-scroll chevrons only when a wide room extends off-screen and blinks them for off-screen hints', () => {
    // Who knows where the milk is differs from game to game: play one where the fox, off-screen right, does.
    const milk = realContent.knowledge['milk-at-bar']!;
    const fox = 'pub-regular-fox' as CharacterId;
    const seed = Array.from({ length: 100 }, (_, i) => i).find((i) => spreadOf(milk, i).holders.includes(fox));
    const base = newGame(realContent, seed);
    const state: GameState = {
      ...base,
      act: '1',
      room: 'high-street',
      at: { ...realContent.rooms['high-street']!.start },
      goals: [
        'arrival',
        'go-crows',
        'meet-crows',
        'convince-sheryl',
        'convince-edgar',
        'get-approval',
        'connect-amps',
        'clean-bathroom',
      ],
      addedGoals: [
        'become-star',
        'go-crows',
        'play-crows',
        'convince-russell',
        'get-job',
        'do-chores',
        'cook-for-chef',
      ],
      flags: { ...base.flags, 'chef-briefed': true, 'job-offered': true },
      known: ['herbs-coop-lead'],
      inventory: { carried: ['guitar', 'map'], pickedUp: ['map'] },
    };
    const { game, eye, leftChevron, rightChevron, panState, frame } = mountReal({
      state,
      pan: { left: false, right: true },
      boundsOf: (id) =>
        id === 'bob-marrow' || id === 'busking-pitch' || id === 'passer-fox'
          ? { x: 1450, y: 300, width: 70, height: 120 } // off-screen right!
          : { x: 500, y: 300, width: 60, height: 80 },
    });

    frame();
    expect(leftChevron.hidden).toBe(true);
    expect(rightChevron.hidden).toBe(false);

    // Clicking the right chevron walks Paws to the right.
    const startX = game.state.at.x;
    rightChevron.click();
    expect(game.state.walk).not.toBeNull();
    expect(game.state.walk!.target.x).toBeGreaterThan(startX);

    // Pressing Eye when target hotspot is off-screen right blinks the right chevron!
    // Clear walk first so think runs cleanly.
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    panState.left = true;
    panState.right = true;
    expect(hintTargetOf(realContent, game.state)).toEqual({ kind: 'hotspot', id: 'passer-fox' });
    eye.click();
    vi.advanceTimersByTime(REVEAL_MS);
    frame();
    expect(leftChevron.hidden).toBe(false);
    expect(rightChevron.hidden).toBe(false);
    expect(rightChevron.classList.contains('hint-blink')).toBe(true);
    expect(leftChevron.classList.contains('hint-blink')).toBe(false);

    // Reaching the right edge hides the right chevron.
    panState.right = false;
    frame();
    expect(rightChevron.hidden).toBe(true);
  });

  it('picks the closest unblocked goal, skipping blocked goals and honoring physical/room distance', () => {
    const base = newGame(realContent);
    const parents = ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'fix-guitar', 'convince-russell', 'get-job', 'do-chores', 'cook-for-chef'];

    // 1. In the Kitchen, Gordon's shopping money in the bag: shop-mend (earlier in act) has nothing
    //    left to do here, so the chef's test is what there is to get on with.
    const inKitchenNearPantry: GameState = {
      ...base,
      act: '1',
      room: 'kitchen',
      at: { x: 3.7, y: -1.8 }, // right beside pantry-closed (x: 3.9)
      goals: ['arrival', 'go-crows', 'meet-crows', 'get-approval', 'connect-amps', 'clean-bathroom'],
      addedGoals: [...parents, 'shop-mend'],
      flags: { ...base.flags, 'chef-briefed': true, 'job-offered': true, 'string-sold-out': true },
      inventory: { carried: ['map', 'broken-guitar', 'ingredient-money'], pickedUp: ['map'] },
    };
    const kitchenHint = nextHintOf(realContent, inKitchenNearPantry);
    expect(kitchenHint?.actionable).toBe(true);
    expect(kitchenHint?.goal.id).toBe('cook-for-chef');
    expect(thoughtOf(realContent, inKitchenNearPantry, 0)).toBe(thoughtOfGoal('cook-for-chef'));

    // 2. Same room, physical proximity: in Mayor's Office with both hairbrush (x: -1.91, new-string)
    //    and Mayor (x: 2.3, get-approval / gave-mane) unblocked, pick whichever is closer to Paws.
    const mayorsLeft: GameState = {
      ...base,
      act: '1',
      room: 'mayors-office',
      at: { x: -2.0, y: -1.3 },
      goals: ['arrival', 'go-crows', 'meet-crows'],
      addedGoals: [...parents, 'shop-mend', 'new-string', 'get-approval', 'lives-here'],
      flags: { ...base.flags, 'mayor-lead': true },
      inventory: { carried: ['map', 'broken-guitar'], pickedUp: ['map'] },
    };
    expect(nextHintOf(realContent, mayorsLeft)).toMatchObject({
      goal: { id: 'new-string' },
      target: { kind: 'hotspot', id: 'hairbrush' },
    });

    const mayorsRight: GameState = {
      ...mayorsLeft,
      at: { x: 2.0, y: -1.0 },
      inventory: { carried: ['map', 'broken-guitar', 'gutter-lane-key'], pickedUp: ['map'] },
    };
    expect(nextHintOf(realContent, mayorsRight)).toMatchObject({
      goal: { id: 'get-approval' },
      target: { kind: 'hotspot', id: 'mayor' },
    });
    expect(thoughtOf(realContent, mayorsRight, 0)).toBe(thoughtOfGoal('get-approval'));

    // 3. Adjacent door (1 hop) beats Town Map (2+ hops): in Kitchen with dirty-plate ready to give
    //    to the goat in the pub right through the kitchen door.
    const kitchenDone: GameState = {
      ...inKitchenNearPantry,
      at: { x: -2.0, y: -1.0 },
      goals: ['arrival', 'go-crows', 'meet-crows', 'get-approval', 'connect-amps', 'clean-bathroom'],
      flags: { ...inKitchenNearPantry.flags, 'pantry-open': true },
      inventory: { carried: ['map', 'broken-guitar', 'ingredient-money', 'butter', 'dirty-plate'], pickedUp: ['map', 'butter', 'dirty-plate'] },
    };
    const doorHint = nextHintOf(realContent, kitchenDone);
    expect(doorHint?.actionable).toBe(true);
    expect(doorHint?.goal.id).toBe('cook-for-chef');
    expect(doorHint?.target).toEqual({ kind: 'hotspot', id: 'door' });
  });
});
