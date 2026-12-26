// @vitest-environment node
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { wornBy } from '../../../src/app/game';
import { readGlb } from '../../../src/assets/glb';
import { loadContent } from '../../../src/content';
import { type GameState, newGame } from '../../../src/domain';

// Alex's report of 2026-12-26: "The backstage pass needs to be visible in the pocket, so we can
// click on it": Mr P. Ano's crew pass is drawn in his back pocket until Paws takes it.
const content = loadContent();
const PASS = 'backstage-pass';
const hotspots = ['shop-owner', 'ano-on-ladder'].map((id) => content.rooms['music-shop']!.hotspots.find((h) => h.id === id)!);

const inTheShop = (over: Partial<GameState>): GameState => ({ ...newGame(content), act: '3', room: 'music-shop', ...over });
const inPocket = (state: GameState) => hotspots.map((h) => wornBy(content, state, h));

describe("the crew pass in Mr P. Ano's back pocket", () => {
  it('is on him in Act 3, at the counter and up the ladder', () => {
    expect(inPocket(inTheShop({}))).toEqual([[PASS], [PASS]]);
  });

  it('is gone once Paws has it, and once the passes are made', () => {
    expect(inPocket(inTheShop({ inventory: { carried: [PASS], pickedUp: [PASS] } }))).toEqual([[], []]);
    expect(inPocket(inTheShop({ goals: ['get-pass'] }))).toEqual([[], []]);
  });

  it('is not there before Act 3', () => {
    expect(inPocket(inTheShop({ act: '1' }))).toEqual([[], []]);
  });

  it('has a node in his model to draw', () => {
    const file = new URL('../../../public/models/characters/shop-owner.glb', import.meta.url);
    const glb = readGlb(new Uint8Array(readFileSync(file)));
    expect(glb.nodes.map((n) => n.name)).toContain(`worn_${PASS}`);
  });
});
