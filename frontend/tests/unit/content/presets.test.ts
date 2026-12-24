import { describe, expect, it } from 'vitest';
import { presetState, presetsOf } from '../../../src/app/presets';
import { loadContent } from '../../../src/content';
import { type ActId, type Condition, type GameState, memoryCandidates, statValue } from '../../../src/domain';
import { allHold, apply, offers } from '../../../src/rules';

// Scenes spec, "Playtest presets": dev mode offers ready-made games that start where a playtest wants to be.
const content = loadContent();
const PRESETS = presetsOf(content);

function started(id: string): GameState {
  const preset = PRESETS.find((p) => p.id === id)!;
  const result = presetState(content, preset);
  if ('problem' in result) throw new Error(`${id}: ${result.problem}`);
  let state = apply(content, result.state, { type: 'begin', ...result.begin }).state;
  // Play the cutscene out: each line and wait in turn.
  for (let i = 0; i < 200 && state.cue; i++) state = apply(content, state, { type: 'tick', dtMs: 10_000 }).state;
  return state;
}

describe('playtest presets', () => {
  it.each(PRESETS.map((p) => [p.id, p] as const))('%s starts on the built-in game', (_, preset) => {
    const result = presetState(content, preset);
    expect(result).not.toHaveProperty('problem');
    if ('problem' in result) return;
    expect(result.state.act).toBe(preset.act);
    if (preset.room) expect(result.state.room).toBe(preset.room);
    expect(allHold(content, result.state, preset.when)).toBe(true);
  });

  it('the amps preset is ready: looking at the amps with the manual opens the patch bay', () => {
    const state = started('amps');
    const amps = content.rooms['holding-pen']!.hotspots.find((h) => h.id === 'amps')!;
    const look = amps.interactions.find((i) => i.verb === 'look' && allHold(content, state, i.when ?? []));
    expect(look?.when).toContainEqual({ has: 'amp-manual' });
    expect(look?.effects.some((e) => 'connect' in e)).toBe(true);
  });

  it('the crows-and-job preset starts in the pub with every crow task and trial chore given, none done', () => {
    const state = started('crows-and-job');
    expect(state.room).toBe('pub');
    expect(state.inventory.carried).toContain('broken-guitar');
    for (const goal of ['fix-guitar', 'own-song', 'lives-here', 'get-approval', 'connect-amps', 'clean-bathroom', 'cook-for-chef']) {
      expect(allHold(content, state, [{ shown: goal } as unknown as Condition]), goal).toBe(true);
      expect(allHold(content, state, [{ goal } as unknown as Condition]), goal).toBe(false);
    }
  });

  it("the after-sm-flat preset stands in the Song Master's flat with the scene investigated and Bark the suspect", () => {
    const state = started('after-sm-flat');
    expect(state.room).toBe('flat');
    expect(allHold(content, state, [{ goal: 'find-suspect' } as unknown as Condition])).toBe(true);
    expect(allHold(content, state, [{ goal: 'find-motive' } as unknown as Condition])).toBe(false);
    expect(state.inventory.carried).toContain('cop-keys');
  });

  it('the case-board preset opens the board on arrival', () => {
    expect(started('case-board').connecting).toBeDefined();
  });

  it('the case-board preset remembers the time out, the glasses and the Song Master, for the song', () => {
    const state = started('case-board');
    const dream = content.rooms['dream']!;
    const compose = dream.hotspots
      .flatMap((h) => h.interactions.flatMap((i) => i.effects))
      .flatMap((e) => ('compose' in e && e.memories ? [e] : []))[0]!;
    const candidates = memoryCandidates(content, state, 'dream', compose);
    for (const memory of ['mem-time-out', 'mem-glasses', 'mem-stormed-out', 'mem-lost-him']) expect(candidates).toContain(memory);
  });

  it('Act 3 presets start with no guitar on his back: he left it behind in Act 2', () => {
    for (const preset of PRESETS.filter((p) => p.act === '3' || p.after?.some((a) => a === '3'))) {
      const result = presetState(content, preset);
      if ('problem' in result) throw new Error(`${preset.id}: ${result.problem}`);
      expect(result.state.inventory.carried, preset.id).not.toContain('guitar');
      expect(result.state.inventory.carried, preset.id).not.toContain('broken-guitar');
    }
  });

  it('the top-spot preset plays the moment the band hits Number One', () => {
    const result = presetState(content, PRESETS.find((p) => p.id === 'top-spot')!);
    if ('problem' in result) throw new Error(result.problem);
    // The feed's first cutscene that holds on arrival is the one that shows the chart with the band on top.
    const cutscene = content.rooms['feed']!.onStart!.find(({ when }) => allHold(content, result.state, when ?? []));
    expect(cutscene?.effects).toContainEqual({ showRanking: 'charts' });
    expect(cutscene?.effects).toContainEqual({ reachGoal: 'top-charts' });
  });

  it("the Act 4 presets set the bartender's bond full or empty", () => {
    expect(statValue(content, started('act4-bond'), 'bond')).toBe(5);
    expect(statValue(content, started('act4-friends'), 'bond')).toBe(0);
    expect(started('act4-bond').room).toBe('pub-closed');
  });

  it.each([
    ['act4-studio', '4-studio'],
    ['act4-star', '4-star'],
    ['act4-online', '4-online'],
    ['act4-songwriter', '4-songwriter'],
    ['act4-band', '4-band'],
  ])('the %s preset goes on from the Encore to %s', (id, ending) => {
    const state = started(id);
    const next = content.acts.find((a) => a.id === '4')!.next!;
    expect(next.find((n) => allHold(content, state, n.when ?? []))?.act).toBe(ending);
    expect(statValue(content, state, 'bond')).toBe(5);
  });

  // Invariant: every progress trigger has a way without the AI. The Encore ends on goodnight, and
  // only on goodnight: no empty glass to show her that would end it by accident.
  it('the Encore can end without the AI: goodnight is offered, and no glass', () => {
    const state = started('act4-friends');
    expect(state.inventory.carried).not.toContain('empty-glass');
    const goodnight = content.characters['bartender']!.triggers!.find((t) => t.id === 'said-goodnight')!;
    const offered = offers(content, state, 'bartender');
    expect(offered).toContainEqual({ kind: 'say', trigger: 'said-goodnight', text: goodnight.ask });
    expect(offered.some((o) => o.kind === 'show')).toBe(false);
  });

  // Requirement: Presets are the game's own (schema 1.99): content/presets.json, which Annie exports.
  it("A game's presets come from its content; one that names what the game hasn't is a warning", async () => {
    const { readContent } = await import('../../../src/content');
    const files = Object.fromEntries(
      Object.entries(import.meta.glob('../../../src/content/**/*.json', { eager: true, import: 'default' })).map(([path, data]) => [
        path.replace(/^.*\/src\/content\//, 'content/'),
        data,
      ]),
    );
    expect(PRESETS.map((p) => p.id)).toContain('crows-and-job');
    const without: Record<string, unknown> = { ...files };
    delete without['content/presets.json'];
    expect(readContent(without).content?.presets).toBeUndefined();
    const bad = {
      presets: [
        { id: 'x', name: 'X', about: 'x', act: 'nope', when: [] },
        { id: 'x', name: 'X', about: 'x', act: '1', room: 'nowhere', when: [{ has: 'no-such-item' }] },
      ],
    };
    const read = readContent({ ...without, 'content/presets.json': bad });
    expect(read.content?.presets).toHaveLength(2);
    const problems = read.warnings.filter((i) => i.file === 'content/presets.json');
    expect(problems.map((p) => p.field)).toEqual(
      expect.arrayContaining(['presets[0].act', 'presets[1].id', 'presets[1].room', 'presets[1].when[0].has']),
    );
  });

  // Requirement: Presets the game can't start.
  it('A preset the story has moved past', () => {
    const preset = { ...PRESETS[0]!, when: [{ has: 'no-such-item' } as unknown as Condition] };
    expect(presetState(content, preset)).toEqual({ problem: 'not in this game: item "no-such-item"' });
    expect(presetState(content, { ...PRESETS[0]!, act: 'nope' as ActId })).toEqual({ problem: 'act: "nope" is not an act of this game' });
  });
});
