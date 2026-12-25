// @vitest-environment node
// What a player sees as the thing is what takes the click: two spots the blind player, going by the picture alone, clicked in vain.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { type Glb, readGlb } from '../../src/assets/glb';
import { loadContent } from '../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../src/domain';
import { apply, isPresent } from '../../src/rules';

const content = loadContent();
const scene = (room: string): Glb => readGlb(readFileSync(resolve(import.meta.dirname, `../../public/models/scenes/${room}.glb`)));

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
});

describe("the bathroom's last stall", () => {
  it('takes a click on the toilet in it, down to the floor', () => {
    const glb = scene('bathroom');
    expect(under(glb, 'hit_last-stall-open')).toContain('proxy_last-stall-open');
    const proxy = glb.nodes.find((node) => node.name === 'proxy_last-stall-open')!;
    const { min, max } = glb.meshes[proxy.mesh!]![0]!.bounds!;
    expect(min[1]).toBeCloseTo(0);
    expect(max[1]).toBeGreaterThan(0.8);
  });
});
