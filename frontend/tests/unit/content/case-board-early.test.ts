import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, fromSave, isSaveGame, isScenery, newGame, toSave } from '../../../src/domain';
import type { Models } from '../../../src/presentation/three3d/models';
import { Room } from '../../../src/presentation/three3d/room';
import { apply } from '../../../src/rules';

// Looking at Starchy's case board opens it from the first photo on, with a slot for each one
// still to find (Alex's -dev report, 2026-12-26), and never gives away what those are.

const content = loadContent();
const FOUND = ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station'];

function office(goals: string[], flags: string[], items: string[] = ['launch-flyer']): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '3',
    room: 'detectives-office',
    at: { ...content.rooms['detectives-office']!.start },
    goals: [...FOUND, ...goals],
    flags: { ...base.flags, ...Object.fromEntries(flags.map((flag) => [flag, true])) },
    inventory: { carried: items, pickedUp: items },
  };
}

function look(state: GameState) {
  let step = apply(content, state, { type: 'activate', hotspot: 'case-board' });
  const events = [...step.events];
  for (let i = 0; i < 400 && (step.state.walk || step.state.cue); i++) {
    step = apply(content, step.state, { type: 'tick', dtMs: 100 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

const SCENE = ['clue-print', 'clue-old-songs'];
const BARK = [...SCENE, 'bark-flat-entered', 'clue-cheese', 'notepad-found', 'clue-cuffs'];
const REST = ['clue-rubbing', 'clue-bark-print', 'clue-alibi'];

describe('the case board with photos still to find', () => {
  it('opens with the first photos up, before Bark is the suspect', () => {
    const { state, events } = look(office(['find-suspect'], SCENE));
    expect(events.filter((e) => e.type === 'said')).toEqual([]);
    expect(state.connecting?.pins.map((p) => p.id)).toEqual(['glass', 'print', 'flyer', 'page']);
    expect(state.connecting?.middle).toBeUndefined();
    for (const { missing } of state.connecting!.missing!) {
      expect(missing).toBeTruthy();
      expect(missing).not.toMatch(/bark|beet|juice|cuff|notepad/i);
    }
  });

  it('opens before the band has talked, and the story waits for them', () => {
    const { state } = look(office(['find-suspect', 'find-motive'], [...BARK, ...REST]));
    expect(state.connecting?.missing?.map((p) => p.id)).toEqual(['song']);
    // The detectives' own scene at the board still plays once they have.
    expect(state.flags['board-pinned']).toBeUndefined();
  });

  it.each([
    ['the paw print', ['clue-print'], []],
    ['the old page', ['clue-old-songs'], []],
    ['the alibi', ['clue-alibi'], []],
    ['the launch flyer', [], ['launch-flyer']],
  ])('opens with only %s found, giving away nothing of the rest', (_name, flags, items) => {
    const { state } = look(office(['find-suspect'], flags, items));
    expect(state.connecting?.pins.length).toBeGreaterThan(0);
    for (const { id, missing } of state.connecting!.missing!) {
      expect(missing).toBeTruthy();
      expect(missing, id).not.toMatch(/bark|beet|juice|cuff|notepad|paw|cheese/i);
    }
  });

  it("keeps strings tied early for the detectives' own scene at the board", () => {
    const early = look(office(['find-suspect', 'find-motive'], [...BARK, ...REST])).state;
    const tied = apply(content, early, { type: 'tieString', a: 'glass', b: 'carton' }).state;
    const close = apply(content, tied, { type: 'closeStrings' });
    expect(close.events).toContainEqual({ type: 'saved' });
    // Through a save and back, as Continue does.
    const save = JSON.parse(JSON.stringify({ ...toSave(close.state, content), savedAt: '2026-12-26T00:00:00Z' }));
    expect(isSaveGame(save)).toBe(true);
    expect(isSaveGame({ ...save, savedStrings: { board: [['glass']] } })).toBe(false);
    const closed = fromSave(save, content);
    let step = apply(content, { ...closed, goals: [...closed.goals, 'question-band'] }, { type: 'begin' });
    for (let i = 0; i < 1000 && !step.state.connecting; i++) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
    }
    expect(step.state.connecting?.hotspot).toBeNull();
    expect(step.state.connecting?.strung).toEqual([['glass', 'carton']]);
  });

  it('answers a right pair only once all its photos are found', () => {
    const tie = (rest: string[]) => {
      const { state } = look(office(['find-suspect', 'find-motive'], [...BARK, ...rest]));
      return apply(content, state, { type: 'tieString', a: 'print', b: 'bark-print' }).events;
    };
    expect(tie(['clue-bark-print'])).toEqual([{ type: 'stringTied', a: 'print', b: 'bark-print' }]);
    expect(tie(['clue-bark-print', 'clue-alibi'])).toEqual([
      { type: 'stringTied', a: 'print', b: 'bark-print', proves: 'c5' },
    ]);
  });

  it('is the same board everywhere it opens: the same photos, by the same ids', () => {
    const boards: string[][] = [];
    const visit = (value: unknown): void => {
      if (typeof value !== 'object' || value === null) return;
      if ('connect' in value) boards.push((value.connect as { id: string }[]).map((pin) => pin.id).sort());
      Object.values(value).forEach(visit);
    };
    visit(content.rooms['detectives-office']);
    expect(boards).toHaveLength(3);
    for (const ids of boards) expect(ids).toEqual(boards[0]);
  });

  it('is only a cork board before there is any evidence', () => {
    const { state } = look(office([], [], []));
    expect(state.connecting).toBeUndefined();
  });
});

describe('the photos pinned to the case board in the room', () => {
  it('leave a click on them to the board behind', async () => {
    const office = content.rooms['detectives-office']!;
    const glb = readFileSync(resolve(import.meta.dirname, '../../../../public/models/scenes/detectives-office.glb'));
    const models = {
      instance: async () => (await new GLTFLoader().parseAsync(new Uint8Array(glb).buffer, '')).scene,
    } as unknown as Models;
    const photos = office.hotspots.filter((h) => h.id.startsWith('board-'));
    expect(photos.length).toBeGreaterThan(8);
    expect(photos.every(isScenery)).toBe(true);
    const build = (scenery: boolean) =>
      Room.build(
        {
          room: 'detectives-office',
          model: office.model,
          units: 'metres',
          entities: ['case-board', ...photos.map((h) => h.id)].map((id) => ({
            hotspot: id,
            node: id,
            visible: true,
            ...(scenery && id !== 'case-board' && { scenery: true }),
          })),
          player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: false },
        } as Parameters<typeof Room.build>[0],
        models,
      );
    const room = await build(true);
    const plain = await build(false);
    const bounds = plain.hotspotBounds('board-bark')!;
    const middle = { x: bounds.x + bounds.width / 2, y: bounds.y + bounds.height / 2 };
    expect(plain.hotspotAt(middle)).toBe('board-bark');
    expect(room.hotspotAt(middle)).toBe('case-board');
    expect(room.hotspotNear(middle, 22)).toBe('case-board');
  });
});
