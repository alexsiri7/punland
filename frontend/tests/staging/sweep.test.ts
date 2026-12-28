import { appendFileSync } from 'node:fs';
import { afterAll, beforeAll, expect, it, vi } from 'vitest';
import { startState } from '../../src/app/draft';
import { loadContent } from '../../src/content';
import type { Condition, GameState } from '../../src/domain';
import { allHold, isPresent, meeting } from '../../src/rules';
import { type Fault, Stage } from './stage';

const content = loadContent();
const env = (globalThis as unknown as { process: { env: Record<string, string | undefined> } }).process.env;
/**
 * Every room's cutscenes and every hotspot's interactions, each played once from a state it holds
 * in, its chat opened, answered and left. About 1,200, which takes some 25 minutes on four cores:
 * run it after a change to close-ups, zooms, who faces whom, a scene model or where people stand.
 *
 *   npm run check:staging                                  # all of it
 *   STAGE_ONLY='^pub/bartender#' npm run check:staging     # the cases a pattern names
 *   STAGE_PART=0/16 npm run check:staging                  # one of 16 parts
 *   STAGE_OUT=/tmp/staging.jsonl ...                       # each case's faults as a line of JSON too
 */
const OUT = env.STAGE_OUT;
/** Someone walking past, or a chair in the corner of the frame, is no fault until it lasts this long, in ms. */
const LASTS: Partial<Record<Fault['kind'], number>> = { 'face-hidden': 3000, 'view-crowded': 3000, 'face-off-frame': 1500 };
const log = (line: object) => OUT && appendFileSync(OUT, JSON.stringify(line) + '\n');
const [PART, PARTS] = (env.STAGE_PART ?? '0/1').split('/').map(Number) as [number, number];
const ONLY = env.STAGE_ONLY ? new RegExp(env.STAGE_ONLY) : null;

beforeAll(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date', 'performance', 'requestAnimationFrame', 'cancelAnimationFrame'] });
});
afterAll(() => vi.useRealTimers());

interface Case {
  name: string;
  act: string;
  room: string;
  when: Condition[];
  hotspot?: string;
  index: number;
}

/** The acts a case is tried in: those its conditions name, else the ones that begin in its room, then any. */
const actsOf = (room: string, when: readonly Condition[]): string[] => {
  const named = when.flatMap((c) => ('act' in c ? [c.act] : 'any' in c ? c.any.flatMap((x) => ('act' in x ? [x.act] : [])) : []));
  return named.length > 0 ? named : [...content.acts.filter((a) => a.start?.room === room), ...content.acts].map((a) => a.id);
};

const cases: Case[] = [];
for (const [id, room] of Object.entries(content.rooms)) {
  room.onStart?.forEach((o, index) => cases.push({ name: `${id}#start${index}`, act: '', room: id, when: [...(o.when ?? [])], index }));
  for (const h of room.hotspots)
    h.interactions.forEach((i, index) => cases.push({ name: `${id}/${h.id}#${index}`, act: '', room: id, when: [...(h.presentWhen ?? []), ...(i.when ?? [])], hotspot: h.id, index }));
}

const mine = cases.filter((c) => !ONLY || ONLY.test(c.name)).filter((_, n) => n % PARTS === PART);

/** A state in which the case plays, or null: tried in each act it can be in, the first that holds. */
function stateFor(c: Case): { act: string; state: GameState } | null {
  for (const act of new Set(actsOf(c.room, c.when))) {
    const start = startState(content, { act, room: c.room, ...(c.hotspot === undefined && { cutscene: c.index }) });
    if ('problem' in start) continue;
    const state = c.hotspot === undefined ? start.state : meeting(content, start.state, c.when);
    if (!allHold(content, state, c.when)) continue;
    if (state.act !== act) continue;
    if (c.hotspot !== undefined) {
      const h = content.rooms[c.room]!.hotspots.find((x) => x.id === c.hotspot)!;
      if (!isPresent(content, state, h)) continue;
    }
    return { act, state };
  }
  return null;
}

it.each(mine)('$name', { timeout: 600_000 }, async (c) => {
  const found = stateFor(c);
  // Its conditions hold in no state that can be made for it (e.g. a day that is over in the act before).
  if (!found) return void log({ case: c.name, skipped: 'no state' });
  let stage: Stage | null = null;
  try {
    stage = await Stage.open(content, found.state, c.hotspot === undefined ? { reaction: c.index } : {});
    await stage.settle(90_000);
    const s = stage;
    const play = async () => {
      for (let n = 0; n < 6; n++) {
        await s.settle(90_000);
        const { state } = s.session;
        if (state.talking !== undefined || state.chat !== undefined) {
          await s.run(6000);
          const reply = s.container.querySelector<HTMLButtonElement>('.dialogue-options button');
          reply?.click();
          await s.run(4000);
          s.leave();
        } else if (state.prompting !== undefined) s.do({ type: 'choose', option: 0 });
        else return;
      }
    };
    await play();
    let gone = '';
    if (c.hotspot !== undefined) {
      if (s.session.state.room !== c.room) gone = `went to ${s.session.state.room} by itself`;
      else {
        s.do({ type: 'activate', hotspot: c.hotspot });
        await play();
      }
    }
    const faults = [...s.faults.values()];
    log({ case: c.name, act: found.act, ms: s.now, ...s.seen, ...(gone && { gone }), faults });
    expect(faults.filter((f) => f.ms >= (LASTS[f.kind] ?? 0))).toEqual([]);
  } finally {
    stage?.close();
  }
});
