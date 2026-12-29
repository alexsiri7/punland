// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, newGame, type RoomId, speechMs } from '../../../src/domain';
import { allHold, apply, isPresent, offers } from '../../../src/rules';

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
const answer = (state: GameState, text: string): Command => {
  const option = state.prompting?.options.findIndex((o) => o.text.includes(text)) ?? -1;
  expect(option, `${text} among ${state.prompting?.options.map((o) => o.text).join(' | ')}`).toBeGreaterThanOrEqual(0);
  return { type: 'answer', option };
};
/** Goes to the second-hand rail and buys what it offers, if it offers anything. */
const shop = (state: GameState): ReturnType<typeof play> => {
  const there = play(state, [go('clothes-rail')]);
  return there.state.prompting ? play(there.state, [answer(there.state, 'Buy')]) : there;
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
    expect(asked.prompting?.options.map((o) => o.text)).toEqual(['Buy them (15 Punds)', 'Not today']);
    const kept = play(asked, [answer(asked, 'Not today')]).state;
    expect(kept.stats.money).toBe(20);
    const bought = play(asked, [answer(asked, 'Buy')]).state;
    expect(bought.stats.money).toBe(5);
    expect(bought.worn).toContain('star-shades');
  });
});

describe("the Boss's jacket", () => {
  const asked = () => {
    const at = act2('coach-station');
    const chat = play(at, [go('bruce-sproutsteen')]).state;
    expect(offers(content, chat, 'bruce-sproutsteen')).toContainEqual({ kind: 'say', trigger: 'jacket-asked', text: "That's a nice jacket. Whose is it?" });
    const told = play(chat, [{ type: 'offer', character: 'bruce-sproutsteen', trigger: 'jacket-asked' }]);
    expect(told.said.slice(-3)).toEqual([
      'Mine, till I find who it belongs to. It wants somebody born to run.',
      'I was born in a shoebox.',
      'And you walked over here.',
    ]);
    paced(told.lines);
    // Asked again: no.
    const chatting = told.state.talking ? told.state : play(told.state, [go('bruce-waiting')]).state;
    const again = offers(content, chatting, 'bruce-sproutsteen').find((o) => o.kind === 'deal')!;
    expect(again).toMatchObject({ deal: 'jacket-again', text: "That's a nice jacket. Whose is it?" });
    const still = play(chatting, [{ type: 'offer', character: 'bruce-sproutsteen', deal: 'jacket-again', action: 'give' }]);
    expect(still.said).toContain('Still walking, I see.');
    return play(still.state, [{ type: 'leave' }]).state;
  };
  const run = (state: GameState, running: boolean) => play({ ...state, at: { x: -2.5, y: -1 } }, [{ type: 'walk', to: { x: 3, y: -1 }, ...(running && { run: true }) }]);

  it('goes to Paws once he has asked and then runs across the station', () => {
    const state = asked();
    expect(run(state, false).said).toEqual([]);
    const { state: after, lines, said } = run(state, true);
    expect(said).toEqual([
      'Hey! Where are you running to?',
      "Nowhere. I was over there, and now I'm here.",
      "Nowhere, flat out. It's like you were born to run. Here. It's yours.",
      "It's still warm.",
      "It's been on fire twice.",
    ]);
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
    expect(said[0]).toBe('Hey! Where are you running to?');
    expect(said).toHaveLength(5);
    expect(after.talking).toBeUndefined();
    expect(after.worn).toContain('bruce-jacket');
  });

  it('is swapped for the leather jacket if he has one, which the rail never sells again', () => {
    const asking = asked();
    const owner = { ...asking, inventory: { ...asking.inventory, carried: [...asking.inventory.carried, 'leather-jacket'] }, worn: ['leather-jacket'] };
    const { state: after, lines, said } = run(owner, true);
    expect(said).toContain("It's still warm. Here's my old one.");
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
    expect(told).toEqual(["I've bought everything worth buying. The rest is a cardigan with a cat on it, and I am a cat. Too much."]);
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

  it('is painted in a cloud of smoke once Paws sends the cop the wrong way, and draws a crowd the next morning', () => {
    const talk = start();
    paced(talk.lines);
    expect(talk.said).toEqual([
      'You never saw me.',
      "I'm looking at you now.",
      "That's what they all say.",
      'Can I help?',
      "Fine. You're the lookout. Look out.",
      'Evening. Anything to report?',
    ]);
    const { state, events, lines, said } = play(talk.state, [answer(talk.state, 'High Street')]);
    paced(lines);
    expect(said).toEqual([
      'Which way is the High Street?',
      'Left, left, left, and left again.',
      "Isn't that here?",
      "Is it? I'd better check.",
      "You asked a policeman the way, and you're not going. That's anarchy.",
      'I live here. I know the way.',
      'Hold still.',
      "That's me. He even got my whiskers right.",
      "Six feet tall on a brick wall — now that's a big image.",
    ]);
    // The sheep on the wall is Paws, and Baa-nksy gone, only once the smoke hides them both.
    expect(events.find((e) => e.type === 'smoked')).toEqual({ type: 'smoked', hotspots: ['mural', 'baa-nksy-act2'], ms: 2400 });
    const smoked = events.findIndex((e) => e.type === 'smoked');
    for (const [type, hotspot] of [['hotspotHidden', 'mural'], ['hotspotHidden', 'baa-nksy-act2'], ['hotspotShown', 'mural-paws']] as const) {
      expect(events.findIndex((e) => e.type === type && e.hotspot === hotspot)).toBeGreaterThan(smoked);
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
    // It goes up by itself as the day turns.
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

  it.each([
    ['sheep painting', ["There's a sheep painting that wall.", 'Good lad.', 'I was looking out. I just said it out loud.']],
    ['Nothing at all', ['Nothing. Nothing at all.', "Nothing? There's always something. Stand aside.", 'I should have had something.']],
  ])('sends Baa-nksy running until the next day on the wrong answer: %s', (text, expected) => {
    const talk = start().state;
    const { state, lines, said } = play(talk, [answer(talk, text)]);
    expect(said).toEqual(expected);
    paced(lines);
    expect(state.flags['portrait-painted']).toBeUndefined();
    expect(here(state, 'baa-nksy-act2')).toBe(false);
    expect(here({ ...state, day: 3 }, 'baa-nksy-act2')).toBe(true);
    // Back where he paints, to be asked again.
    const { target } = content.rooms.alley!.hotspots.find((h) => h.id === 'baa-nksy-act2')!;
    expect(state.placed['alley/baa-nksy-act2']).toEqual('at' in target && target.at);
    // And a second time, the day after that.
    const again = play({ ...state, day: 3 }, [go('baa-nksy-act2')]).state;
    const second = play(again, [answer(again, text)]).state;
    expect(here(second, 'baa-nksy-act2')).toBe(false);
    expect(here({ ...second, day: 4 }, 'baa-nksy-act2')).toBe(true);
  });

  it("puts the same picture on Act 3's wanted posters", () => {
    const online = { ...act2('trending'), act: '3' };
    expect(play(online, [go('trend-paws')]).said).toContain("That's my school photo.");
    const drawn = { ...online, flags: { ...online.flags, 'portrait-painted': true, 'portrait-up': true } };
    expect(here(drawn, 'trend-paws')).toBe(false);
    expect(play(drawn, [go('trend-wanted')]).said).toContain("Same picture. They've only added the word WANTED.");
  });
});

describe('the Long Lunch', () => {
  it('brings Kim from Trending to the pub, and down to the rehearsal, where she films it', () => {
    const took = play(act2('kitchen'), [go('hot-dog-flyer')]);
    expect(took.said).toEqual(['The hot dog!']);
    expect(took.state.inventory.carried).toContain('hot-dog-flyer');

    const online = { ...took.state, room: 'trending', at: { ...content.rooms.trending!.start } };
    const shown = play(online, [go('kim-kar-dachshund'), { type: 'offer', character: 'kim-kar-dachshund', item: 'hot-dog-flyer' }]).state;
    expect(shown.flags['kim-coming']).toBe(true);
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
    const { state, lines, said } = play(asked, [answer(asked, 'Yes')]);
    const at = said.indexOf('My back half started dancing ten minutes ago. I came down to see why.');
    expect(said.slice(at, at + 3)).toEqual([
      'My back half started dancing ten minutes ago. I came down to see why.',
      'Are you filming all of us?',
      "I'm filming all of me. You're behind it. Keep playing.",
    ]);
    paced(lines.slice(0, at + 4));
    expect(state.stats['music-quality']! - basement.stats['music-quality']!).toBe(114);
    expect(state.stats['online-presence']! - basement.stats['online-presence']!).toBe(23);

    // Once: the next rehearsal is without her.
    const next = play({ ...state, room: basement.room, at: basement.at }, [go('stage-dark')]).state;
    expect(play(next, [answer(next, 'Yes')]).said.join()).not.toContain('back half');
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
    expect(said).toEqual([
      "My ceiling's dripping in my tea,",
      'Flat 2 keeps shouting up at me,',
      'will both of you please let me be,',
      "and nobody's fixed the ceiling.",
      "Cold tea, cold pipes, and the boiler's rattling the whole landing — guess that's a warm and moving voice.",
    ]);
    expect(state.stats.lyrics! - before.stats.lyrics!).toBe(250);
    expect(state.flags['verse-right']).toBe(true);
    expect(here(state, 'complaints')).toBe(false);
    expect(play(state, [go('complaints-verse')]).said).toEqual(said.slice(0, 4));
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
