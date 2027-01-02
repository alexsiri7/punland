// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, COMPLAINTS_SOLVED_LINES, type GameEvent, type GameState, isCopInWindow, newGame, type RoomId, speechMs } from '../../../src/domain';
import { allHold, apply, isPresent, offers } from '../../../src/rules';
import { found, having, hotspotIn, linesOf, nonEmpty, triggerIn } from './files';

// Act 2's shortcut puzzles (progress spec, "Shortcuts to fame"): each optional, once, and worth a
// lot in one of the four things the charts score.

const content = loadContent();

/** Runs the commands until nothing plays, with the time each line was said at. */
function play(state: GameState, commands: readonly Command[]) {
  const events: GameEvent[] = [];
  const lines: { line: string; by: string | null; at: number }[] = [];
  let ms = 0;
  const take = (step: { state: GameState; events: GameEvent[] }) => {
    events.push(...step.events);
    for (const e of step.events) if (e.type === 'said') lines.push({ line: e.line, by: e.by ?? null, at: ms });
    state = step.state;
  };
  for (const command of commands) {
    take(apply(content, state, command));
    for (let i = 0; (state.walk || state.cue) && i < 4000; i++) {
      ms += 50;
      take(apply(content, state, { type: 'tick', dtMs: 50 }));
    }
  }
  return { state, events, lines, said: lines.map((l) => l.line) };
}

/** Act 2 with the band's page made, in `room`. */
function act2(room: string, more: Partial<GameState> = {}): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '2',
    day: 2,
    weekStartDay: 1,
    room: room as RoomId,
    at: { ...content.rooms[room]!.start },
    goals: ['help-close', 'make-page'],
    addedGoals: ['prime-slot', 'make-page', 'top-charts'],
    visited: [...new Set([...base.visited, room])],
    ...more,
    flags: { ...base.flags, 'online-open': true, 'page-made': true, ...more.flags },
  };
}
const go = (hotspot: string): Command => ({ type: 'activate', hotspot });
const answerOption = (state: GameState, pick: (option: { text: string; effects: readonly object[] }) => boolean): Command => {
  const option = state.prompting?.options.findIndex(pick) ?? -1;
  expect(option).toBeGreaterThanOrEqual(0);
  return { type: 'answer', option };
};
/** Goes to the second-hand rail and buys what it offers, if it offers anything. */
const shop = (state: GameState): ReturnType<typeof play> => {
  const there = play(state, [go('clothes-rail')]);
  return there.state.prompting ? play(there.state, [answerOption(there.state, (o) => o.effects.length > 0)]) : there;
};
const here = (state: GameState, id: string) => {
  const h = content.rooms[state.room]!.hotspots.find((x) => x.id === id)!;
  return isPresent(content, state, h);
};
/** No line covers the one before it: each stays up for as long as it takes to read. */
function paced(lines: { line: string; at: number }[]) {
  lines.slice(1).forEach((l, i) => expect(l.at - lines[i]!.at, `"${lines[i]!.line}" is covered by "${l.line}"`).toBeGreaterThanOrEqual(Math.min(speechMs(lines[i]!.line), 4000) - 50));
}

describe('the second-hand rail', () => {
  it('says what it has and what it costs, and sells nothing unasked (blind run 2026-12-28)', () => {
    const base = act2('high-street');
    const rich: GameState = { ...base, stats: { ...base.stats, money: 20 } };
    const asked = play(rich, [go('clothes-rail')]).state;
    expect(asked.stats.money).toBe(20);
    const shadesPrompt = hotspotIn(content, 'high-street', 'clothes-rail').interactions
      .find((i) => JSON.stringify(i.when).includes('"not":{"has":"star-shades"}') && JSON.stringify(i.when).includes('"atLeast":15'))!
      .effects.find((e) => 'prompt' in e)!;
    const expectedOptions = 'options' in shadesPrompt ? shadesPrompt.options.map((o) => o.text) : [];
    expect(asked.prompting?.options.map((o) => o.text)).toEqual(expectedOptions);
    const kept = play(asked, [answerOption(asked, (o) => o.effects.length === 0)]).state;
    expect(kept.stats.money).toBe(20);
    const bought = play(asked, [answerOption(asked, (o) => o.effects.length > 0)]).state;
    expect(bought.stats.money).toBe(5);
    expect(bought.worn).toContain('star-shades');
  });
});

describe("the Boss's jacket", () => {
  const jacketTrigger = triggerIn(content, 'bruce-sproutsteen', 'jacket-asked');
  const jacketAgain = content.characters['bruce-sproutsteen']!.deals!.find((d) => d.id === 'jacket-again')!;
  const jacketWatch = content.watches.find((w) => w.id === 'act2-boss-jacket')!;
  const jacketSwapWatch = content.watches.find((w) => w.id === 'act2-boss-jacket-swap')!;

  const asked = () => {
    const at = act2('coach-station');
    const chat = play(at, [go('bruce-sproutsteen')]).state;
    expect(offers(content, chat, 'bruce-sproutsteen')).toContainEqual({ kind: 'say', trigger: 'jacket-asked', text: nonEmpty(jacketTrigger.ask, 'ask on bruce-sproutsteen/jacket-asked') });
    const told = play(chat, [{ type: 'offer', character: 'bruce-sproutsteen', trigger: 'jacket-asked' }]);
    const expectedTold = [nonEmpty(jacketTrigger.line, 'line on bruce-sproutsteen/jacket-asked'), ...linesOf(jacketTrigger.onFire)];
    expect(told.said.slice(-expectedTold.length)).toEqual(expectedTold);
    paced(told.lines);
    // Asked again: no.
    const chatting = told.state.talking ? told.state : play(told.state, [go('bruce-waiting')]).state;
    const again = offers(content, chatting, 'bruce-sproutsteen').find((o) => o.kind === 'deal')!;
    expect(again).toMatchObject({ deal: 'jacket-again', text: nonEmpty(jacketAgain.say, 'say on jacket-again') });
    const still = play(chatting, [{ type: 'offer', character: 'bruce-sproutsteen', deal: 'jacket-again', action: 'give' }]);
    expect(still.said).toContain(nonEmpty(jacketAgain.gives.line, 'gives.line on jacket-again'));
    return play(still.state, [{ type: 'leave' }]).state;
  };
  const run = (state: GameState, running: boolean) => play({ ...state, at: { x: -2.5, y: -1 } }, [{ type: 'walk', to: { x: 3, y: -1 }, ...(running && { run: true }) }]);

  it('goes to Paws once he has asked and then runs across the station', () => {
    const state = asked();
    expect(run(state, false).said).toEqual([]);
    const { state: after, lines, said } = run(state, true);
    expect(said).toEqual(linesOf(jacketWatch.effects));
    paced(lines);
    expect(after.inventory.carried).toContain('bruce-jacket');
    expect(after.worn).toContain('bruce-jacket');
    expect(after.stats.looks! - state.stats.looks!).toBe(120);
    // Once.
    expect(run(after, true).said).toEqual([]);
  });

  // Report of 26 December 2026: any running there will do, to whatever he double-clicks.
  it.each(['bruce-waiting', 'cop', 'bench', 'board'])('goes to Paws when he runs to %s, before anything else happens there', (hotspot) => {
    const state = asked();
    const to = content.rooms['coach-station']!.hotspots.find((h) => h.id === hotspot)!.walkTo;
    const far = { x: to.x > 0 ? to.x - 2.5 : to.x + 2.5, y: -0.6 };
    const { state: after, said } = play({ ...state, at: far }, [{ type: 'activate', hotspot, run: true }]);
    const watchLines = linesOf(jacketWatch.effects);
    expect(said[0]).toBe(watchLines[0]);
    expect(said).toHaveLength(watchLines.length);
    expect(after.talking).toBeUndefined();
    expect(after.worn).toContain('bruce-jacket');
  });

  it('is swapped for the leather jacket if he has one, which the rail never sells again', () => {
    const asking = asked();
    const owner = { ...asking, inventory: { ...asking.inventory, carried: [...asking.inventory.carried, 'leather-jacket'] }, worn: ['leather-jacket'] };
    const { state: after, lines, said } = run(owner, true);
    expect(said).toEqual(linesOf(jacketSwapWatch.effects));
    paced(lines);
    expect(after.worn).toEqual(['bruce-jacket']);
    expect(after.inventory.carried).not.toContain('leather-jacket');
    expect(after.stats.looks! - owner.stats.looks!).toBe(120);
    expect(run(after, true).said).toEqual([]);

    const rich: GameState = { ...after, room: 'high-street' as RoomId, at: { ...content.rooms['high-street']!.start }, stats: { ...after.stats, money: 500 } };
    let shopping = rich;
    let told: string[] = [];
    for (let i = 0; i < 4; i++) ({ state: shopping, said: told } = shop(shopping));
    expect(shopping.inventory.carried).not.toContain('leather-jacket');
    expect(shopping.worn).toContain('bruce-jacket');
    const soldOut = linesOf(having(hotspotIn(content, 'high-street', 'clothes-rail').interactions, { has: 'star-shades' }, { has: 'sequin-scarf' }));
    expect(told).toEqual(soldOut);
  });

  it('comes off when he buys the leather jacket, and in the acts that dress him', () => {
    const has: GameState = { ...run(asked(), true).state, room: 'high-street' as RoomId, at: { ...content.rooms['high-street']!.start } };
    let shopping: GameState = { ...has, stats: { ...has.stats, money: 500 } };
    for (let i = 0; i < 3; i++) shopping = shop(shopping).state;
    expect(shopping.worn).toContain('leather-jacket');
    expect(shopping.worn).not.toContain('bruce-jacket');

    // Wherever the story puts the leather jacket on him, it takes the other off first.
    const lists: unknown[][] = [];
    const walk = (value: unknown): void => {
      if (Array.isArray(value)) lists.push(value);
      if (typeof value === 'object' && value !== null) Object.values(value).forEach(walk);
    };
    walk([content.acts, content.rooms, content.watches]);
    const effect = (list: unknown[], key: string, item: string) => list.findIndex((e) => (e as Record<string, unknown> | null)?.[key] === item);
    const dressed = lists.filter((list) => effect(list, 'wear', 'leather-jacket') >= 0);
    expect(dressed.length).toBeGreaterThanOrEqual(3);
    for (const list of dressed) {
      expect(effect(list, 'takeOff', 'bruce-jacket')).toBeGreaterThanOrEqual(0);
      expect(effect(list, 'takeOff', 'bruce-jacket')).toBeLessThan(effect(list, 'wear', 'leather-jacket'));
    }
  });

  it('is not given for running before he has asked about it', () => {
    expect(run(act2('coach-station'), true).said).toEqual([]);
  });
});

describe('the Baa-nksy portrait', () => {
  const start = () => play(act2('alley'), [go('baa-nksy-act2')]);
  const baaInteraction = hotspotIn(content, 'alley', 'baa-nksy-act2').interactions.find(
    (i) => !i.when && i.effects.some((e) => 'prompt' in e),
  )!;
  const baaPrompt = baaInteraction.effects.find((e) => 'prompt' in e)!;
  const baaOptions = 'options' in baaPrompt ? baaPrompt.options : [];
  const introLines = linesOf(baaInteraction.effects.slice(0, baaInteraction.effects.indexOf(baaPrompt)));

  const settleWithEvents = (initial: GameState) => {
    const events: GameEvent[] = [];
    const lines: { line: string; by: string | null; at: number }[] = [];
    let ms = 0;
    let state = initial;
    for (let i = 0; (state.walk || state.cue) && i < 4000; i++) {
      const res = apply(content, state, { type: 'tick', dtMs: 50 });
      ms += 50;
      state = res.state;
      events.push(...res.events);
      for (const e of res.events) if (e.type === 'said') lines.push({ line: e.line, by: e.by ?? null, at: ms });
    }
    return { state, events, lines };
  };

  it('is painted in a cloud of smoke once Paws warns Baa-nksy on the map lookout, and draws a crowd the next morning', () => {
    const talk = start();
    paced(talk.lines);
    expect(talk.said).toEqual(introLines);
    const accept = answerOption(talk.state, (o) => o.effects.some((e) => 'lookout' in e));
    let { state } = play(talk.state, [accept]);
    expect(state.lookout).toBeDefined();
    let warned = false;
    for (let i = 0; i < 300 && state.lookout; i++) {
      if (!warned && isCopInWindow(state.lookout)) {
        state = apply(content, state, { type: 'lookoutAlert' }).state;
        warned = true;
      }
      state = apply(content, state, { type: 'tick', dtMs: 100 }).state;
    }
    expect(warned).toBe(true);
    expect(state.lookout).toBeUndefined();
    const settled = settleWithEvents(state);
    state = settled.state;
    expect(settled.events.find((e) => e.type === 'smoked')).toEqual({ type: 'smoked', hotspots: ['mural', 'baa-nksy-act2'], ms: 2400 });
    const smoked = settled.events.findIndex((e) => e.type === 'smoked');
    for (const [type, hotspot] of [['hotspotHidden', 'mural'], ['hotspotHidden', 'baa-nksy-act2'], ['hotspotShown', 'mural-paws']] as const) {
      expect(settled.events.findIndex((e) => e.type === type && e.hotspot === hotspot)).toBeGreaterThan(smoked);
    }
    expect(state.flags['portrait-painted']).toBe(true);
    expect(here(state, 'baa-nksy-act2')).toBe(false);
    expect(here(state, 'mural')).toBe(false);
    expect(here(state, 'mural-paws')).toBe(true);
    expect(here(state, 'gawper-henny-lennox')).toBe(false);

    // The next morning, on the way in from the High Street.
    const up = content.watches.find((w) => w.id === 'act2-portrait-up')!;
    expect(allHold(content, state, up.when)).toBe(false);
    expect(allHold(content, { ...state, day: 3 }, up.when)).toBe(true);
    const turned = play({ ...state, dayPending: 'end' }, [{ type: 'tick', dtMs: 50 }]).state;
    expect(turned.day).toBe(3);
    expect(turned.flags['portrait-up']).toBe(true);
    const morning = play({ ...turned, room: 'alley' as RoomId, at: { ...content.rooms.alley!.start } }, [go('door')]).state;
    const back = play(morning, [go('alley')]);
    expect(back.state.room).toBe('alley');
    expect(back.said).toEqual([]);
    expect(back.state.stats['online-presence']! - state.stats['online-presence']!).toBe(120);
    expect(here(back.state, 'mural')).toBe(false);
    expect(here(back.state, 'mural-paws')).toBe(true);
    expect(here(back.state, 'gawper-henny-lennox')).toBe(true);
  });

  it('has a decline option and keeps Baa-nksy available to retry after a mistimed lookout', () => {
    expect(baaOptions.length).toBeGreaterThanOrEqual(2);
    const decline = answerOption(start().state, (o) => !o.effects.some((e) => 'lookout' in e));
    const declined = play(start().state, [decline]);
    expect(declined.state.lookout).toBeUndefined();
    expect(declined.state.flags['portrait-painted']).toBeUndefined();
    expect(here(declined.state, 'baa-nksy-act2')).toBe(true);

    // Too early sets baanksy-tried and allows retrying right away.
    const talk = start().state;
    const accept = answerOption(talk, (o) => o.effects.some((e) => 'lookout' in e));
    let early = play(talk, [accept]).state;
    early = apply(content, early, { type: 'lookoutAlert' }).state;
    for (let i = 0; i < 80 && early.lookout; i++) {
      early = apply(content, early, { type: 'tick', dtMs: 100 }).state;
    }
    early = settleWithEvents(early).state;
    expect(early.flags['portrait-painted']).toBeUndefined();
    expect(early.flags['baanksy-tried']).toBe(true);
    expect(here(early, 'baa-nksy-act2')).toBe(true);

    // Too late sets baanksy-tried and allows retrying right away.
    const talk2 = play(early, [go('baa-nksy-act2')]).state;
    const accept2 = answerOption(talk2, (o) => o.effects.some((e) => 'lookout' in e));
    let late = play(talk2, [accept2]).state;
    for (let i = 0; i < 250 && late.lookout; i++) {
      late = apply(content, late, { type: 'tick', dtMs: 100 }).state;
    }
    late = settleWithEvents(late).state;
    expect(late.flags['portrait-painted']).toBeUndefined();
    expect(late.flags['baanksy-tried']).toBe(true);
    expect(here(late, 'baa-nksy-act2')).toBe(true);
  });

  it("puts the same picture on Act 3's wanted posters", () => {
    const saysOf = (room: string, id: string) => {
      const says = hotspotIn(content, room, id).interactions.flatMap((i) =>
        i.effects.flatMap((e) => ('say' in e && e.say.trim() !== '' ? [e.say] : [])),
      );
      found(says[0], `say on ${room}/${id}`);
      return says;
    };
    const online = { ...act2('trending'), act: '3' };
    expect(play(online, [go('trend-paws')]).said).toEqual(saysOf('trending', 'trend-paws'));
    const drawn = { ...online, flags: { ...online.flags, 'portrait-painted': true, 'portrait-up': true } };
    expect(here(drawn, 'trend-paws')).toBe(false);
    expect(play(drawn, [go('trend-wanted')]).said).toEqual(saysOf('trending', 'trend-wanted'));
  });
});

describe('the Long Lunch', () => {
  it('brings Kim from Trending to the pub, and down to the rehearsal, where she films it', () => {
    const took = play(act2('kitchen'), [go('hot-dog-flyer')]);
    expect(took.said).toEqual(linesOf(hotspotIn(content, 'kitchen', 'hot-dog-flyer')));
    expect(took.state.inventory.carried).toContain('hot-dog-flyer');

    const online = { ...took.state, room: 'trending', at: { ...content.rooms.trending!.start } };
    const shown = play(online, [go('kim-kar-dachshund'), { type: 'offer', character: 'kim-kar-dachshund', item: 'hot-dog-flyer' }]).state;
    expect(shown.flags['kim-coming']).toBe(true);
    expect(shown.flags['influencers-fed']).toBeUndefined();
    expect(shown.inventory.carried).not.toContain('hot-dog-flyer');
    expect(here(shown, 'kim-kar-dachshund')).toBe(false);
    expect(here({ ...shown, room: 'pub', at: { ...content.rooms.pub!.start } }, 'kim-kar-dachshund')).toBe(true);

    const basement: GameState = {
      ...shown,
      room: 'holding-pen',
      at: { ...content.rooms['holding-pen']!.start },
      band: [{ character: 'bob-marrow', instrument: 'guitar' }],
      flags: { ...shown.flags, 'basement-rehearsals': true, 'crows-agreed': true, 'bartender-upstairs': true },
    };
    const asked = play(basement, [go('stage-dark')]).state;
    const rehearse = answerOption(asked, (o) => o.effects.length > 0);
    const chosen = asked.prompting!.options[rehearse.type === 'answer' ? rehearse.option : -1]!;
    const kimLines = linesOf(chosen.effects.filter((e) => 'say' in e && e.by === 'kim-kar-dachshund')).map((l) =>
      l.replace('{band}', 'the band'),
    );
    const { state, lines, said } = play(asked, [rehearse]);
    const at = said.indexOf(kimLines[0]!);
    expect(at).toBeGreaterThanOrEqual(0);
    expect(said).toEqual(expect.arrayContaining(kimLines));
    paced(lines.slice(0, at + 6));
    expect(state.flags['influencers-fed']).toBe(true);
    expect(state.stats['music-quality']! - basement.stats['music-quality']!).toBe(114);
    expect(state.stats['online-presence']! - basement.stats['online-presence']!).toBe(253);
    expect(state.stats.followers! - basement.stats.followers!).toBe(270);

    // Once: the next rehearsal is without her.
    const next = play({ ...state, room: basement.room, at: basement.at }, [go('stage-dark')]).state;
    const nextSaid = play(next, [answerOption(next, (o) => o.effects.length > 0)]).said;
    for (const line of kimLines) expect(nextSaid).not.toContain(line);
  });
});

describe('the complaints wall', () => {
  const arrange = (slots: readonly (string | null)[]) => {
    const opened = play(act2('gutter-lobby'), [go('complaints')]);
    expect(opened.state.complaintsBoard).toBeDefined();
    const step = play(opened.state, [{ type: 'solveComplaintsBoard', slots }]);
    paced(step.lines);
    return { state: step.state, said: step.lines.map((l) => l.line) };
  };

  it('is a verse once each note complains about the one before', () => {
    const before = act2('gutter-lobby');
    const { state, said } = arrange(['flat-2', 'flat-3', 'flat-5']);
    expect(said).toEqual(COMPLAINTS_SOLVED_LINES);
    expect(state.stats.lyrics! - before.stats.lyrics!).toBe(250);
    expect(state.flags['verse-right']).toBe(true);
    expect(here(state, 'complaints')).toBe(false);
    expect(play(state, [go('complaints-verse')]).said).toEqual(linesOf(hotspotIn(content, 'gutter-lobby', 'complaints-verse')));
  });

  it.each([
    [['flat-3', 'flat-2', 'flat-5']],
    [['flat-2', 'flat-1', 'flat-5']],
    [['flat-2', 'flat-3', 'flat-6']],
  ])('keeps the corkboard open in any other order, and can be tried again: %s', (order) => {
    const { state } = arrange(order);
    expect(state.stats.lyrics).toBe(act2('gutter-lobby').stats.lyrics);
    expect(state.complaintsBoard).toBeDefined();
    const closed = play(state, [{ type: 'closeComplaintsBoard' }]).state;
    expect(closed.complaintsBoard).toBeUndefined();
    const again = play(closed, [go('complaints')]).state;
    expect(again.complaintsBoard).toBeDefined();
  });

  it('can be left without solving', () => {
    const { state } = play(act2('gutter-lobby'), [go('complaints')]);
    expect(state.complaintsBoard).toBeDefined();
    const closed = play(state, [{ type: 'closeComplaintsBoard' }]).state;
    expect(closed.complaintsBoard).toBeUndefined();
    expect(here(closed, 'complaints')).toBe(true);
  });
});
