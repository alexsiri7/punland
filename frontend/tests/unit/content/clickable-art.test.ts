// @vitest-environment node
// What a player sees as the thing is what takes the click: two spots the blind player, going by the picture alone, clicked in vain.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { type Glb, readGlb } from '../../../src/assets/glb';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../../src/domain';
import type { Models } from '../../../src/presentation/three3d/models';
import { Room } from '../../../src/presentation/three3d/room';
import { apply, isPresent } from '../../../src/rules';

const content = loadContent();
const file = (room: string) => readFileSync(resolve(import.meta.dirname, `../../../public/models/scenes/${room}.glb`));
const scene = (room: string): Glb => readGlb(file(room));

function under(glb: Glb, name: string): string[] {
  const names = (index: number): string[] => {
    const node = glb.nodes[index]!;
    return [node.name, ...node.children.flatMap(names)];
  };
  return names(glb.nodes.findIndex((node) => node.name === name));
}

function click(state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  let step = apply(content, state, command);
  const events = [...step.events];
  for (let guard = 0; (step.state.walk || step.state.cue) && guard < 4000; guard++) {
    step = apply(content, step.state, { type: 'tick', dtMs: 100 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

describe("the kitchen's mixing bowl", () => {
  const kitchen = content.rooms.kitchen!;
  const bowl = kitchen.hotspots.find((h) => h.id === 'mixing-bowl')!;
  const inKitchen = (briefed: boolean): GameState => {
    const base = newGame(content);
    return { ...base, act: '1', room: 'kitchen', at: { ...kitchen.start }, flags: { ...base.flags, 'chef-briefed': briefed } };
  };

  it('is the bowl drawn on the counter, not the dish rack', () => {
    expect(bowl.target).toEqual({ node: 'mixing-bowl' });
    expect(under(scene('kitchen'), 'hit_mixing-bowl')).toContain('mixing-bowl');
  });

  it('comes off the counter once Gordon has asked for the omelette, and only from there', () => {
    const early = click(inKitchen(false), { type: 'activate', hotspot: 'mixing-bowl' }).state;
    expect(early.inventory.carried).not.toContain('mixing-bowl');
    const rack = click(inKitchen(true), { type: 'activate', hotspot: 'dish-rack' }).state;
    expect(rack.inventory.carried).not.toContain('mixing-bowl');
    const taken = click(inKitchen(true), { type: 'activate', hotspot: 'mixing-bowl' }).state;
    expect(taken.inventory.carried).toContain('mixing-bowl');
    expect(isPresent(content, taken, bowl)).toBe(false);
  });

  it('stays gone while the omelette is cooked and served', () => {
    const base = inKitchen(true);
    let state: GameState = {
      ...base,
      flags: { ...base.flags, 'bowl-egg': true, 'bowl-herbs': true, 'bowl-butter': true, 'bowl-milk': true },
      inventory: { carried: ['mixing-bowl'], pickedUp: [] },
      addedGoals: ['cook-for-chef'],
    };
    const use = (item: string, hotspot: string) => {
      for (const command of [{ type: 'select', item }, { type: 'activate', hotspot }] as Command[]) {
        state = apply(content, state, command).state;
        for (let guard = 0; (state.walk || state.cue) && guard < 4000; guard++) {
          expect(isPresent(content, state, bowl)).toBe(false);
          state = apply(content, state, { type: 'tick', dtMs: 100 }).state;
        }
        expect(isPresent(content, state, bowl)).toBe(false);
      }
    };
    use('mixing-bowl', 'stove');
    expect(state.inventory.carried).toContain('omelette-pan');
    state = { ...state, inventory: { ...state.inventory, carried: ['herb-omelette'] } };
    use('herb-omelette', 'gordon-ram-sey');
    expect(state.goals).toContain('cook-for-chef');
  });
});

describe("the bathroom's last stall", () => {
  it('takes a click on the toilet in it, from the cistern down to its foot', async () => {
    const bathroom = content.rooms.bathroom!;
    const models = { instance: async () => (await new GLTFLoader().parseAsync(new Uint8Array(file('bathroom')).buffer, '')).scene } as unknown as Models;
    const room = await Room.build(
      {
        room: 'bathroom',
        model: bathroom.model,
        units: 'metres',
        entities: [{ hotspot: 'last-stall-open', node: 'last-stall-open', visible: true }],
        player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: false },
      } as Parameters<typeof Room.build>[0],
      models,
    );
    // The toilet as the open stall shows it, in the scene's 1280 x 640 pixels.
    for (const y of [440, 455, 468, 480]) expect(room.hotspotAt({ x: 1180, y }), `at ${y}`).toBe('last-stall-open');
    expect(room.hotspotAt({ x: 700, y: 560 })).toBeNull();
    room.setVisible('last-stall-open', false);
    expect(room.hotspotAt({ x: 1180, y: 468 })).toBeNull();
  });
});

describe("the Song Master's intercom", () => {
  it('takes Paws up when he says so', () => {
    const base = newGame(content);
    const street = content.rooms['high-street']!;
    const state: GameState = { ...base, act: '1', room: 'high-street', at: { ...street.start }, flags: { ...base.flags, invited: true } };
    // The lesson plays up there and ends back on the street, so it is the going up that is checked.
    const { events } = click(state, { type: 'activate', hotspot: 'intercom' });
    expect(events.find((event) => event.type === 'roomChanged')).toMatchObject({ room: 'flat' });
  });
});
