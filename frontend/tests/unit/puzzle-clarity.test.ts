// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import { type Command, type GameState, newGame } from '../../src/domain';
import { createInventoryBar } from '../../src/presentation/ui/inventory';
import { apply, offers } from '../../src/rules';

const content = loadContent();

function play(state: GameState, commands: Command[]) {
  let current = state;
  const events: ReturnType<typeof apply>['events'] = [];
  for (const command of commands) {
    const out = apply(content, current, command);
    current = out.state;
    events.push(...out.events);
    let guard = 0;
    while ((current.walk !== null || current.cue !== null) && guard++ < 400) {
      const next = apply(content, current, { type: 'tick', dtMs: 500 });
      current = next.state;
      events.push(...next.events);
    }
  }
  return { state: current, events };
}

describe('Puzzle clarity & UX improvements (Acts 1-4)', () => {
  it('Act 1: alley spray can graffitis NO FOXES -> NO LOXES, lets Foxy enter, then arms anti-graffiti tech', () => {
    const start: GameState = {
      ...newGame(content),
      act: '1',
      room: 'high-street',
      addedGoals: ['become-star', 'play-crows', 'convince-russell', 'get-job', 'do-chores', 'cook-for-chef', 'get-egg'],
      flags: { arrived: true, 'crows-marked': true },
    };

    // Before graffiti: follow-to-coop is blocked (not yet ready) and clean sign is visible.
    expect(offers(content, start, 'pub-regular-fox').some((o) => o.kind === 'say' && o.trigger === 'follow-to-coop')).toBe(false);

    // Go down the alley, pick up spray-can, return to High Street, spray the outside sign.
    const sprayed = play(start, [
      { type: 'activate', hotspot: 'alley' },
      { type: 'activate', hotspot: 'spray-can' },
      { type: 'activate', hotspot: 'door' },
      { type: 'select', item: 'spray-can' },
      { type: 'activate', hotspot: 'no-foxes-outside-clean' },
    ]);
    expect(sprayed.state.room).toBe('high-street');
    expect(sprayed.state.inventory.carried).toContain('spray-can');
    expect(sprayed.state.flags['sign-graffitied']).toBe(true);
    expect(sprayed.events.some((e) => e.type === 'said' && e.line.includes('NO LOXES'))).toBe(true);

    // After graffiti: Foxy agrees to come in for vinegar.
    const foxReady = offers(content, sprayed.state, 'pub-regular-fox');
    expect(foxReady.some((o) => o.kind === 'say' && o.trigger === 'follow-to-coop')).toBe(true);

    const laid = play(sprayed.state, [
      { type: 'activate', hotspot: 'passer-fox' },
      { type: 'trigger', character: 'pub-regular-fox', trigger: 'follow-to-coop' },
      { type: 'leave' },
      { type: 'activate', hotspot: 'co-op-door' },
      { type: 'activate', hotspot: 'laid-egg' },
      { type: 'activate', hotspot: 'door' },
    ]);
    expect(laid.state.inventory.carried).toContain('egg');
    expect(laid.state.flags['egg-laid']).toBe(true);
    expect(laid.state.room).toBe('high-street');

    // Back outside: armoured anti-graffiti sign blocks spray-can!
    const blocked = play(laid.state, [
      { type: 'select', item: 'spray-can' },
      { type: 'activate', hotspot: 'no-foxes-outside-shielded' },
    ]);
    expect(blocked.events.some((e) => e.type === 'said' && e.line.includes('ANTI-GRAFFITI DEFENCE'))).toBe(true);
  });

  it('Act 1/3 Kitchen: taking all cheese switches bell to empty and Act 3 butter dish is empty', () => {
    const kitStart: GameState = {
      ...newGame(content),
      act: '1',
      room: 'kitchen',
      flags: { 'pantry-open': true, 'cheese-unchained': true },
    };
    const taken = play(kitStart, [{ type: 'activate', hotspot: 'cheese-bell' }]);
    expect(taken.state.flags['cheese-taken']).toBe(true);
    expect(taken.state.inventory.carried).toContain('cheese');

    const act3Kit: GameState = { ...taken.state, act: '3', goals: ['get-butter'] };
    const bellRes = play(act3Kit, [{ type: 'activate', hotspot: 'cheese-bell-empty' }]);
    expect(bellRes.events.some((e) => e.type === 'said' && /empty glass bell/i.test(e.line))).toBe(true);
    const butterRes = play(act3Kit, [{ type: 'activate', hotspot: 'butter-dish' }]);
    expect(butterRes.events.some((e) => e.type === 'said' && /Nothing I need in here/i.test(e.line))).toBe(true);
  });

  it('Act 3: 4th-wall launch-flyer pickup in timeline + cheese-smudge -> Follow the cheese -> surprise reveal in Bark flat', () => {
    // 1. Online Stories gives launch-flyer directly with 4th-wall motivation line.
    const tlStart: GameState = {
      ...newGame(content),
      act: '3',
      room: 'timeline',
      flags: { 'news-missing': true, 'news-row': true, 'news-wanted': true },
    };
    const tl = play(tlStart, [{ type: 'activate', hotspot: 'stories' }]);
    expect(tl.state.inventory.carried).toContain('launch-flyer');
    expect(tl.events.some((e) => e.type === 'said' && e.line === "I'll keep this for motivation.")).toBe(true);

    // 2. Crime scene requires cheese-smudge beside the door; Husk says Follow the cheese without naming Bark as suspect.
    const flatStart: GameState = {
      ...newGame(content),
      act: '3',
      room: 'flat',
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys'],
      addedGoals: ['find-suspect'],
      flags: { 'crime-scene-entered': true },
    };
    const crime = play(flatStart, [
      { type: 'activate', hotspot: 'beet-print' },
      { type: 'activate', hotspot: 'crime-sheets' },
      { type: 'activate', hotspot: 'cheese-smudge' },
    ]);
    expect(crime.state.flags['clue-cheese-smudge']).toBe(true);
    expect(crime.state.goals).toContain('find-suspect');
    expect(crime.state.known).not.toContain('bark-is-suspect');
    expect(crime.events.some((e) => e.type === 'said' && e.line === 'My nose says: Follow the cheese!')).toBe(true);

    // 3. Landing in Bark's flat from the anonymous cheese sack triggers the surprise reveal & bark-is-suspect.
    const coopSack: GameState = {
      ...crime.state,
      room: 'co-op',
      flags: { ...crime.state.flags, 'sack-seen': true },
      inventory: { carried: ['sardine-tin', 'pumpkin', 'sugar-doughnut'], pickedUp: [] },
      stats: { ...crime.state.stats, 'sack-weight': 8, weight: 7 },
    };
    const delivered = play(coopSack, [
      { type: 'activate', hotspot: 'cheese-sack' },
      { type: 'answer', option: 0 },
    ]);
    expect(delivered.state.room).toBe('bark-flat');
    expect(delivered.state.flags['bark-flat-entered']).toBe(true);
    expect(delivered.state.known).toContain('bark-is-suspect');
    expect(delivered.events.some((e) => e.type === 'said' && e.line.includes("BARK ANTHONY'S?!"))).toBe(true);
  });

  it('Act 3: Beet cop pencil trigger sets cop-chatty cleanly', () => {
    const start: GameState = {
      ...newGame(content),
      act: '3',
      room: 'coach-station',
      inventory: { carried: ['incognito-glasses', 'pencil'], pickedUp: [] },
      flags: { 'went-home': true, 'back-in-punland': true },
    };
    const res = play(start, [
      { type: 'select', item: 'pencil' },
      { type: 'activate', hotspot: 'cop' },
    ]);
    expect(res.state.flags['cop-chatty']).toBe(true);
  });

  it('UX: Bag renders Use on… for targetable items without onUse (glasses, spray can)', () => {
    const state: GameState = {
      ...newGame(content),
      inventory: { carried: ['incognito-glasses', 'spray-can', 'map'], pickedUp: [] },
    };
    const session = new GameSession(content, state, { save: async () => {} });
    const bar = createInventoryBar(document, session, { hover: () => {} });
    document.body.append(bar.element);
    bar.bag.click();
    const useOnLabels = [...bar.element.querySelectorAll('.inventory-use-on')].map((el) => el.getAttribute('aria-label'));
    expect(useOnLabels).toEqual(expect.arrayContaining(['Use Glasses on…', 'Use Spray can on…', 'Use Map on…']));
    bar.element.remove();
  });

  it('UX: Case Board persists partial strings across early closeStrings', () => {
    const start: GameState = {
      ...newGame(content),
      act: '3',
      room: 'detectives-office',
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'find-suspect', 'find-motive', 'question-band'],
      inventory: { carried: ['incognito-glasses', 'map', 'launch-flyer'], pickedUp: ['launch-flyer'] },
      flags: { 'board-pinned': true, 'clue-bark-print': true, 'clue-rubbing': true, 'bark-flat-entered': true },
    };
    const closed = play(start, [
      { type: 'activate', hotspot: 'case-board' },
      { type: 'tieString', a: 'glass', b: 'carton' },
      { type: 'closeStrings' },
    ]);
    expect(closed.state.savedStrings?.['detectives-office/case-board']).toEqual([['glass', 'carton']]);

    const reopened = play(closed.state, [{ type: 'activate', hotspot: 'case-board' }]);
    expect(reopened.state.connecting?.strung).toEqual([['glass', 'carton']]);
  });

  it('UX: Act 2 join deals are tagged with endsDay', () => {
    const start: GameState = {
      ...newGame(content),
      act: '2',
      room: 'high-street',
      stats: { ...newGame(content).stats, score: 500, 'street-buzz': 5 },
      fired: ['bob-marrow/reveal:join'],
    };
    const bobOffers = offers(content, start, 'bob-marrow');
    const joinOffer = bobOffers.find((o) => o.kind === 'deal' && o.deal === 'join' && o.action === 'give');
    expect(joinOffer?.kind === 'deal' && joinOffer.endsDay).toBe(true);
  });
});
