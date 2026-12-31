import { readFileSync, existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { patrols } from '../../../src/app/patrol';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { type FloorPoint, insidePolygon, newGame, walkSpace } from '../../../src/domain';
import { apply, isPresent } from '../../../src/rules';

// Automated multi-minute NPC walkability, stuck-detection, server lifecycle, and ghost-visitor
// regression tests across real room content and GLB place/seat anchors.

interface GlbAnchors {
  places: Record<string, FloorPoint>;
  seats: Record<string, FloorPoint>;
}

/** Reads `place_<id>` and `seat_<id>` world XZ floor coordinates from a scene GLB. */
function readGlbAnchors(roomId: string): GlbAnchors {
  const glbPath = resolve(__dirname, `../../../public/models/scenes/${roomId}.glb`);
  if (!existsSync(glbPath)) return { places: {}, seats: {} };
  const buf = readFileSync(glbPath);
  const gltf = JSON.parse(buf.toString('utf8', 20, 20 + buf.readUInt32LE(12))) as {
    nodes: { name?: string; children?: number[]; matrix?: number[]; translation?: number[]; rotation?: number[]; scale?: number[] }[];
  };
  const parent = new Array<number>(gltf.nodes.length).fill(-1);
  gltf.nodes.forEach((n, i) => (n.children ?? []).forEach((c) => (parent[c] = i)));
  const mul = (a: number[], b: number[]): number[] => {
    const out = new Array<number>(16).fill(0);
    for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++) for (let k = 0; k < 4; k++) out[c * 4 + r]! += a[k * 4 + r]! * b[c * 4 + k]!;
    return out;
  };
  const local = (n: (typeof gltf.nodes)[number]): number[] => {
    if (n.matrix) return n.matrix;
    const t = n.translation ?? [0, 0, 0];
    const [qx = 0, qy = 0, qz = 0, qw = 1] = n.rotation ?? [0, 0, 0, 1];
    const [sx = 1, sy = 1, sz = 1] = n.scale ?? [1, 1, 1];
    const x2 = qx + qx;
    const y2 = qy + qy;
    const z2 = qz + qz;
    const xx = qx * x2;
    const xy = qx * y2;
    const xz = qx * z2;
    const yy = qy * y2;
    const yz = qy * z2;
    const zz = qz * z2;
    const wx = qw * x2;
    const wy = qw * y2;
    const wz = qw * z2;
    return [
      (1 - (yy + zz)) * sx, (xy + wz) * sx, (xz - wy) * sx, 0,
      (xy - wz) * sy, (1 - (xx + zz)) * sy, (yz + wx) * sy, 0,
      (xz + wy) * sz, (yz - wx) * sz, (1 - (xx + yy)) * sz, 0,
      t[0]!, t[1]!, t[2]!, 1,
    ];
  };
  const worldPos = (idx: number): FloorPoint => {
    const chain: number[] = [];
    for (let i = idx; i !== -1; i = parent[i]!) chain.push(i);
    let m = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
    for (let k = chain.length - 1; k >= 0; k--) m = mul(m, local(gltf.nodes[chain[k]!]!));
    return { x: m[12]!, y: m[14]! };
  };
  const places: Record<string, FloorPoint> = {};
  const seats: Record<string, FloorPoint> = {};
  gltf.nodes.forEach((n, i) => {
    if (!n.name) return;
    if (n.name.startsWith('place_')) places[n.name.slice(6)] = worldPos(i);
    if (n.name.startsWith('seat_')) seats[n.name.slice(5)] = worldPos(i);
  });
  return { places, seats };
}

interface SimResult {
  maxJumpByNpc: Map<string, number>;
  maxStallMsByNpc: Map<string, number>;
  offFloorWalkFramesByNpc: Map<string, number>;
  holdsByNpc: Map<string, { at: number; model: string | null; pos: FloorPoint | undefined }[]>;
  placesServed: string[];
  gesturesByNpc: Map<string, string[]>;
  movedOffstageNpcs: Set<string>;
}

/** Simulates a real room for `durationMs` at `dtMs` frames and records walkability metrics. */
function simulateRoom(roomId: string, act: string, durationMs = 120_000, dtMs = 50): SimResult {
  const content = loadContent();
  const room = content.rooms[roomId]!;
  const anchors = readGlbAnchors(roomId === 'co-op-later' ? 'co-op' : roomId);
  const walk = walkSpace(room.units);
  const floorS = room.walkable.map((p) => walk.to(p));
  const state = { ...newGame(content), act, room: roomId, at: { ...room.start }, facing: 'front' as const };
  const session = new GameSession(content, state, { save: async () => {} });

  const npcPos = new Map<string, FloorPoint>();
  const npcClip = new Map<string, string>();
  const isAway = (id: string) => (session.state.away ?? []).includes(id);
  for (const h of room.hotspots) {
    if ('entity' in h.target && isPresent(content, session.state, h)) {
      npcPos.set(h.id, { ...h.target.at });
      npcClip.set(h.id, h.target.pose === 'sit' ? 'sit' : 'idle');
    }
  }

  const maxJumpByNpc = new Map<string, number>();
  const maxStallMsByNpc = new Map<string, number>();
  const offFloorWalkFramesByNpc = new Map<string, number>();
  const holdsByNpc = new Map<string, { at: number; model: string | null; pos: FloorPoint | undefined }[]>();
  const placesServed: string[] = [];
  const gesturesByNpc = new Map<string, string[]>();
  const movedOffstageNpcs = new Set<string>();

  let simTime = 0;
  const renderer = {
    moveEntity(hotspot: string, _from: FloorPoint, to: FloorPoint) {
      if (!isPresent(content, session.state, room.hotspots.find((h) => h.id === hotspot)!)) {
        // An offstage routine visitor whose routine isn't in this room must never move.
        const h = room.hotspots.find((x) => x.id === hotspot);
        if (h?.routine !== undefined) movedOffstageNpcs.add(hotspot);
      }
      const prev = npcPos.get(hotspot);
      if (prev && !isAway(hotspot)) {
        const d = Math.hypot(to.x - prev.x, to.y - prev.y);
        // Ignore the legitimate spawn jump right as a visitor re-enters after being away.
        const prevClip = npcClip.get(hotspot);
        if (prevClip === 'walk') {
          maxJumpByNpc.set(hotspot, Math.max(maxJumpByNpc.get(hotspot) ?? 0, d));
        }
      }
      npcPos.set(hotspot, { ...to });
    },
    play(who: string, clip: string) {
      npcClip.set(who, clip);
    },
    face() {},
    hold(who: string, model: string | null) {
      const list = holdsByNpc.get(who) ?? [];
      list.push({ at: simTime, model, pos: npcPos.get(who) ? { ...npcPos.get(who)! } : undefined });
      holdsByNpc.set(who, list);
    },
    turn() {},
    turnToward() {},
    gesture(who: string, clip: string) {
      const list = gesturesByNpc.get(who) ?? [];
      list.push(clip);
      gesturesByNpc.set(who, list);
    },
    sit() {},
    through() {},
    placeProp(at: string, model: string | null) {
      if (model !== null) placesServed.push(at);
    },
    setPropState() {},
    propStates() {
      return [];
    },
    placePoint(at: string) {
      return anchors.places[at] ?? null;
    },
    seatPoint(seat: string) {
      return anchors.seats[seat] ?? null;
    },
    heldStates() {
      return ['full', 'empty'];
    },
  };

  let seed = 1234567;
  const rng = () => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };

  const rounds = patrols(session, renderer, rng);
  rounds.shown();

  const prevPos = new Map<string, FloorPoint>();
  const stallMs = new Map<string, number>();

  for (let t = 0; t < durationMs; t += dtMs) {
    simTime = t;
    rounds.frame(dtMs);
    for (const [id, pos] of npcPos) {
      if (isAway(id)) {
        stallMs.set(id, 0);
        prevPos.delete(id);
        continue;
      }
      if (npcClip.get(id) === 'walk') {
        const prev = prevPos.get(id);
        if (prev) {
          const moved = Math.hypot(pos.x - prev.x, pos.y - prev.y);
          if (moved < 0.005) {
            const s = (stallMs.get(id) ?? 0) + dtMs;
            stallMs.set(id, s);
            maxStallMsByNpc.set(id, Math.max(maxStallMsByNpc.get(id) ?? 0, s));
          } else {
            stallMs.set(id, 0);
          }
          if (!insidePolygon(walk.to(pos), floorS)) {
            offFloorWalkFramesByNpc.set(id, (offFloorWalkFramesByNpc.get(id) ?? 0) + 1);
          }
        }
        prevPos.set(id, { ...pos });
      } else {
        stallMs.set(id, 0);
        prevPos.set(id, { ...pos });
      }
    }
  }

  return { maxJumpByNpc, maxStallMsByNpc, offFloorWalkFramesByNpc, holdsByNpc, placesServed, gesturesByNpc, movedOffstageNpcs };
}

describe('NPC walkability and stuck-detection across rooms', () => {
  it('pub: zero teleports, zero sustained stalls, third-crow and dolly stay on floor, bartender serves bar behind counter', () => {
    // Run long enough to cover Dolly's full visit away->return cycle (180s).
    const res = simulateRoom('pub', '1', 180_000, 50);

    // No continuously walking NPC ever teleports.
    for (const [id, jump] of res.maxJumpByNpc) {
      expect(jump, `${id} teleported ${jump.toFixed(2)}m`).toBeLessThan(0.45);
    }
    // No NPC sustains a long walking stall.
    for (const [id, stall] of res.maxStallMsByNpc) {
      expect(stall, `${id} stalled ${stall}ms`).toBeLessThan(1500);
    }
    // Floor walkers stay on the walkable polygon (bartender walks behind the bar counter).
    expect(res.offFloorWalkFramesByNpc.get('third-crow') ?? 0).toBe(0);
    expect(res.offFloorWalkFramesByNpc.get('dolly-partridge') ?? 0).toBe(0);
    expect(res.offFloorWalkFramesByNpc.get('melonia') ?? 0).toBe(0);

    // Bartender serves bar stools behind the bar, while Dolly serves the floor tables.
    expect(res.placesServed).toEqual(expect.arrayContaining(['bar-stool-1', 'bar-stool-2', 'banquette-1', 'banquette-3', 'banquette-4']));
    expect(res.gesturesByNpc.get('bartender') ?? []).toContain('give');
    expect(res.gesturesByNpc.get('dolly-partridge') ?? []).toContain('give');

    // Dolly never drops her tray mid-room: every drop happens at kitchen-hatch or as she exits into the kitchen.
    const dollyHolds = res.holdsByNpc.get('dolly-partridge') ?? [];
    const trayPickups = dollyHolds.filter((h) => h.model === 'object/tray');
    expect(trayPickups.length).toBeGreaterThanOrEqual(2);
    const trayDrops = dollyHolds.filter((h) => h.model === null && h.pos !== undefined);
    expect(trayDrops.length).toBeGreaterThanOrEqual(1);
    for (const drop of trayDrops) {
      const distToKitchen = Math.hypot(drop.pos!.x - 3.65, drop.pos!.y - -1.66);
      expect(distToKitchen, `tray dropped mid-room at t=${drop.at}ms pos=(${drop.pos!.x.toFixed(2)},${drop.pos!.y.toFixed(2)})`).toBeLessThan(0.8);
    }
  });

  it('co-op & co-op-later: floor staff and shoppers stay on walkable floor with zero teleports or ghost routine visitors', () => {
    for (const [roomId, act] of [
      ['co-op', '1'],
      ['co-op-later', '4-jingle'],
    ] as const) {
      const res = simulateRoom(roomId, act, 120_000, 50);
      expect([...res.movedOffstageNpcs]).toEqual([]);
      for (const [id, jump] of res.maxJumpByNpc) {
        expect(jump, `${roomId}/${id} teleported ${jump.toFixed(2)}m`).toBeLessThan(0.45);
      }
      for (const [id, stall] of res.maxStallMsByNpc) {
        expect(stall, `${roomId}/${id} stalled ${stall}ms`).toBeLessThan(1500);
      }
      // Every floor walker stays on the walkable polygon (cluck-berry patrols behind the checkout counter).
      for (const id of ['egg-sheeran', 'eggy-pop', 'henny-lennox', 'broody-mars', 'shopper-radish', 'shopper-onion']) {
        expect(res.offFloorWalkFramesByNpc.get(id) ?? 0, `${roomId}/${id} walked off floor`).toBe(0);
      }
    }
  });

  it('high-street, coach-station, kitchen, music-shop: zero sustained stalls, teleports, or ghost routine interference', () => {
    for (const [roomId, act] of [
      ['high-street', '3'],
      ['coach-station', '1'],
      ['kitchen', '1'],
      ['music-shop', '1'],
    ] as const) {
      const res = simulateRoom(roomId, act, 90_000, 50);
      expect([...res.movedOffstageNpcs]).toEqual([]);
      for (const [id, jump] of res.maxJumpByNpc) {
        expect(jump, `${roomId}/${id} teleported ${jump.toFixed(2)}m`).toBeLessThan(0.45);
      }
      for (const [id, stall] of res.maxStallMsByNpc) {
        expect(stall, `${roomId}/${id} stalled ${stall}ms`).toBeLessThan(1500);
      }
    }
  });
});

describe('sitting down', () => {
  // Scenes spec, "The player sits", scenario "Sitting down to talk".
  it('an interaction that sits the player first brings them right up to the seat, wherever they come from', () => {
    const content = loadContent();
    const far: string[] = [];
    const checked = new Set<string>();
    for (const [id, room] of Object.entries(content.rooms)) {
      const { seats } = readGlbAnchors(room.model.replace(/^scene\//, ''));
      const starts = [room.start, ...room.hotspots.map((h) => h.walkTo)];
      for (const hotspot of room.hotspots) {
        for (const interaction of hotspot.interactions) {
          const first = interaction.effects[0];
          if (!first || !('sit' in first) || first.by !== undefined || interaction.item !== undefined) continue;
          const seat = seats[first.sit];
          expect(seat, `${id}: seat ${first.sit}`).toBeDefined();
          // This interaction alone, whatever the story asks for it.
          const { when: _, ...open } = interaction;
          const { presentWhen: __, ...present } = hotspot;
          const staged = {
            ...content,
            rooms: { ...content.rooms, [id]: { ...room, hotspots: room.hotspots.map((h) => (h === hotspot ? { ...present, interactions: [open] } : h)) } },
          };
          // A chat also opens, sitting them first, for an item the character has no use for.
          const chats = interaction.effects.some((e) => 'talk' in e || 'converse' in e);
          const hands = chats && 'entity' in hotspot.target ? [null, 'broken-guitar'] : [null];
          for (const [at, selected] of starts.flatMap((at) => hands.map((item) => [at, item] as const))) {
            const start = { ...newGame(staged), room: id, at, selected, ...(selected && { inventory: { carried: [selected], pickedUp: [selected] } }) };
            let step = apply(staged, start, { type: 'activate', hotspot: hotspot.id });
            for (let i = 0; i < 400 && !step.events.some((e) => e.type === 'sat'); i++) step = apply(staged, step.state, { type: 'tick', dtMs: 50 });
            expect(step.events.some((e) => e.type === 'sat'), `${id}/${hotspot.id} sits`).toBe(true);
            checked.add(`${id}/${hotspot.id}`);
            const metres = Math.hypot(seat!.x - step.state.at.x, seat!.y - step.state.at.y);
            if (metres > 0.6) far.push(`${id}/${hotspot.id} from (${at.x}, ${at.y})${selected ? ` with ${selected}` : ''}: ${metres.toFixed(2)} m`);
          }
        }
      }
    }
    expect([...checked]).toEqual(expect.arrayContaining(['inbox/starchy', 'inbox/husk']));
    expect(far).toEqual([]);
  });

  it("a seated character's floor point is at its seat, so the floor it blocks is where it is drawn", () => {
    const apart: string[] = [];
    let checked = 0;
    for (const [id, room] of Object.entries(loadContent().rooms)) {
      const { seats } = readGlbAnchors(room.model.replace(/^scene\//, ''));
      for (const { id: hotspot, target } of room.hotspots) {
        if (!('entity' in target) || target.seat === undefined) continue;
        const seat = seats[target.seat];
        expect(seat, `${id}: seat ${target.seat}`).toBeDefined();
        checked++;
        const metres = Math.hypot(seat!.x - target.at.x, seat!.y - target.at.y);
        if (metres > 0.5) apart.push(`${id}/${hotspot}: ${metres.toFixed(2)} m`);
      }
    }
    expect(checked).toBeGreaterThan(0);
    expect(apart).toEqual([]);
  });
});
