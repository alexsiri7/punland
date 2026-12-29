// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { type Command, type GameState, newGame } from '../../../src/domain';
import { createInventoryBar } from '../../../src/presentation/ui/inventory';
import { apply, isPresent, offers } from '../../../src/rules';
import { having, hotspotIn, linesOf } from './files';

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

const said = (events: ReturnType<typeof apply>['events']) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
/** The lines of what `item` does used on `room`'s hotspot `id`. */
const usedOn = (room: string, id: string, item: string) =>
  linesOf(hotspotIn(content, room, id).interactions.find((i) => i.item === item));

describe('Puzzle clarity & UX improvements (Acts 1-4)', () => {
  it('Act 1: alley spray can graffitis NO FOXES -> NO LOXES, lets Foxy enter, then arms anti-graffiti tech', () => {
    const start: GameState = {
      ...newGame(content),
      act: '1',
      room: 'high-street',
      addedGoals: ['become-star', 'play-crows', 'convince-russell', 'get-job', 'do-chores', 'cook-for-chef'],
      flags: { arrived: true, 'crows-marked': true, 'chef-briefed': true },
    };

    // Before graffiti: follow-to-coop is blocked (not yet ready) and clean sign is visible.
    expect(offers(content, start, 'pub-regular-fox').some((o) => o.kind === 'say' && o.trigger === 'follow-to-coop')).toBe(false);

    // Go down the alley, Baa-nksy hands over the spray-can, return to High Street, spray the outside sign.
    const sprayed = play(start, [
      { type: 'activate', hotspot: 'alley' },
      { type: 'activate', hotspot: 'door' },
      { type: 'select', item: 'spray-can' },
      { type: 'activate', hotspot: 'no-foxes-outside-clean' },
    ]);
    expect(sprayed.state.room).toBe('high-street');
    expect(sprayed.state.inventory.carried).toContain('spray-can');
    expect(sprayed.state.flags['sign-graffitied']).toBe(true);
    expect(said(sprayed.events)).toEqual(expect.arrayContaining(usedOn('high-street', 'no-foxes-outside-clean', 'spray-can')));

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

    // The hen comes over to where the egg drops first, and only then takes fright and lays it.
    const eggScene = having(content.rooms['co-op']!.onStart, { set: 'egg-laid' }).effects;
    const enterAt = eggScene.findIndex((e) => 'enter' in e);
    const moveAfterEnter = eggScene.findIndex((e, i) => i > enterAt && 'move' in e && e.move === 'eggy-pop');
    const foxLine = linesOf(eggScene.slice(enterAt + 1, moveAfterEnter))[0]!;
    const frightLine = linesOf(eggScene.slice(moveAfterEnter + 1))[0]!;
    const step = (test: (e: (typeof laid.events)[number]) => boolean) => laid.events.findIndex(test);
    const fox = step((e) => e.type === 'said' && e.line === foxLine);
    const over = laid.events.findIndex((e, i) => i > fox && e.type === 'entityMoved' && e.hotspot === 'eggy-pop');
    const fright = step((e) => e.type === 'said' && e.line === frightLine);
    const egg = step((e) => e.type === 'hotspotShown' && e.hotspot === 'laid-egg');
    expect(fox).toBeGreaterThan(-1);
    expect(over).toBeGreaterThan(fox);
    expect(fright).toBeGreaterThan(over);
    expect(egg).toBeGreaterThan(fright);
    const eggAt = content.rooms['co-op']!.hotspots.find((h) => h.id === 'laid-egg')!.target as { at: { x: number; y: number } };
    const hen = laid.state.placed['co-op/eggy-pop']!;
    expect(Math.hypot(hen.x - eggAt.at.x, hen.y - eggAt.at.y)).toBeLessThan(0.6);
    // Moved for the visit only: she is back on her rounds the next time he comes in.
    const again = play(laid.state, [{ type: 'activate', hotspot: 'co-op-door' }]);
    expect(again.state.room).toBe('co-op');
    expect(again.state.placed['co-op/eggy-pop']).toBeUndefined();

    // Back outside: armoured anti-graffiti sign blocks spray-can!
    const blocked = play(laid.state, [
      { type: 'select', item: 'spray-can' },
      { type: 'activate', hotspot: 'no-foxes-outside-shielded' },
    ]);
    expect(said(blocked.events)).toEqual(usedOn('high-street', 'no-foxes-outside-shielded', 'spray-can'));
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
    expect(said(bellRes.events)).toEqual(linesOf(hotspotIn(content, 'kitchen', 'cheese-bell-empty')));
    const butterRes = play(act3Kit, [{ type: 'activate', hotspot: 'butter-dish' }]);
    expect(said(butterRes.events)).toEqual(linesOf(having(hotspotIn(content, 'kitchen', 'butter-dish').interactions, { act: '3' })));
    expect(butterRes.state.inventory.carried).not.toContain('butter');
  });

  it('Act 3: 4th-wall launch-flyer pickup in timeline + cheese-smudge -> Follow the cheese -> surprise reveal in Bark flat', () => {
    // 1. Online Stories gives launch-flyer directly, and the cat has a last word on keeping it.
    const tlStart: GameState = {
      ...newGame(content),
      act: '3',
      room: 'timeline',
      flags: { 'news-missing': true, 'news-row': true, 'news-wanted': true },
    };
    const tl = play(tlStart, [{ type: 'activate', hotspot: 'stories' }]);
    expect(tl.state.inventory.carried).toContain('launch-flyer');
    const news = having(hotspotIn(content, 'timeline', 'stories').interactions, { give: 'launch-flyer' }).effects;
    const given = news.findIndex((e) => 'give' in e);
    expect(said(tl.events)).toEqual(expect.arrayContaining(linesOf(news.slice(given))));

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
    const trail = content.watches.find((w) => w.id === 'act3-suspect')!;
    expect(said(crime.events)).toEqual(expect.arrayContaining(linesOf(trail)));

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
    expect(said(delivered.events)).toEqual(
      expect.arrayContaining(linesOf(having(content.rooms['bark-flat']!.onStart, { flag: 'sack-delivered' }))),
    );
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
    expect(useOnLabels).toEqual(['incognito-glasses', 'spray-can', 'map'].map((id) => `Use ${content.items[id]!.name} on…`));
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
    expect(Object.values(closed.state.savedStrings ?? {})).toEqual([[['glass', 'carton']]]);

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

  it('Act 1: High Street pspsps hook draws Paws into alley where Baa-nksy hands over the spray-can, flees & leaves the sheep mural', () => {
    const start: GameState = {
      ...newGame(content),
      act: '1',
      room: 'high-street',
      addedGoals: ['become-star', 'play-crows', 'convince-russell', 'get-job', 'do-chores', 'cook-for-chef'],
      flags: { arrived: true, 'crows-marked': true, 'chef-briefed': true },
    };
    const psst = play(start, [{ type: 'begin' }]);
    expect(psst.state.flags['alley-psst-heard']).toBe(true);
    const hook = linesOf(having(content.rooms['high-street']!.onStart, { set: 'alley-psst-heard' }));
    expect(said(psst.events)).toEqual(hook);

    // It goes on calling from the alley until he has been down it.
    expect(play(psst.state, [{ type: 'call', call: 0, n: 0 }]).events).toContainEqual({ type: 'said', line: content.rooms['high-street']!.calls![0]!.say[0], by: 'baa-nksy', call: true });

    const alley = play(psst.state, [
      { type: 'activate', hotspot: 'alley' },
      { type: 'activate', hotspot: 'mural' },
    ]);
    expect(alley.state.room).toBe('alley');
    expect(alley.state.flags['baanksy-fled']).toBe(true);
    expect(alley.state.inventory.carried).toContain('spray-can');
    const handover = linesOf(having(content.rooms.alley!.onStart, { give: 'spray-can' }));
    const mural = linesOf(having(hotspotIn(content, 'alley', 'mural').interactions, { act: '1' }));
    expect(said(alley.events).slice(-handover.length - mural.length)).toEqual([...handover, ...mural]);
    const back = play(alley.state, [{ type: 'activate', hotspot: 'door' }]);
    expect(back.state.room).toBe('high-street');
    expect(play(back.state, [{ type: 'call', call: 0, n: 0 }]).events).toEqual([]);
  });

  it('Act 2: hungry gloomy Ozzy Owlsbourne eats browser-cookie and accepts all to join the band', () => {
    const start: GameState = {
      ...newGame(content),
      act: '2',
      room: 'pub',
      goals: ['help-close'],
      inventory: { carried: ['map', 'browser-cookie'], pickedUp: ['browser-cookie'] },
      stats: { ...newGame(content).stats, score: 50 },
    };
    // Before cookie: join deal is not ready, feed-cookie is offered via show.
    const preOffers = offers(content, start, 'ozzy-owlsbourne');
    expect(preOffers.some((o) => o.kind === 'deal' && o.deal === 'join' && o.action === 'give')).toBe(false);
    expect(preOffers.some((o) => o.kind === 'show' && o.item === 'browser-cookie')).toBe(true);

    // Giving browser-cookie via Use Cookie on Ozzy consumes cookie, sets ozzy-fed, and unlocks join!
    const fed = play(start, [
      { type: 'select', item: 'browser-cookie' },
      { type: 'activate', hotspot: 'ozzy-owlsbourne' },
    ]);
    expect(fed.state.flags['ozzy-fed']).toBe(true);
    expect(fed.state.inventory.carried).not.toContain('browser-cookie');
    const cookie = content.characters['ozzy-owlsbourne']!.deals!.find((d) => d.id === 'feed-cookie')!;
    expect(said(fed.events)).toContain(cookie.gives!.line);

    const postOffers = offers(content, fed.state, 'ozzy-owlsbourne');
    expect(postOffers.some((o) => o.kind === 'deal' && o.deal === 'join' && o.action === 'give')).toBe(true);
  });

  it('Act 3: Lionel Rent-chie keeps a museum on the ground floor, the stairs roped off until Felix talks his way past the rope', () => {
    const mapStart: GameState = {
      ...newGame(content),
      act: '3',
      room: 'map',
      inventory: { carried: ['incognito-glasses', 'map'], pickedUp: ['incognito-glasses'] },
      worn: ['incognito-glasses'],
      flags: { 'room-rented': true, 'went-home': true, 'back-in-punland': true },
    };
    // The pin leads to the ground floor, where Lionel receives his visitors (Alex's report of 2026-12-26).
    const entered = play(mapStart, [{ type: 'activate', hotspot: 'paws-room' }]);
    expect(entered.state.room).toBe('gutter-lobby');
    expect(entered.state.flags['rentchie-tour-seen']).toBe(true);
    expect(said(entered.events)).toEqual(expect.arrayContaining(linesOf(having(content.rooms['gutter-lobby']!.onStart, { set: 'rentchie-tour-seen' }))));
    const bed = hotspotIn(content, 'paws-room', 'bed').interactions;

    // The stairs are roped off until rentchie-let-in is true.
    const blocked = play(entered.state, [{ type: 'activate', hotspot: 'paws-door' }]);
    expect(blocked.state.room).toBe('gutter-lobby');
    const rope = hotspotIn(content, 'gutter-lobby', 'paws-door').interactions;
    expect(said(blocked.events)).toEqual(linesOf(having(rope, { act: '3' }, { not: { flag: 'rentchie-let-in' } })));

    // Convincing Rent-chie via let-felix-in trigger opens the stairs, and he stays down there.
    const letIn = play(blocked.state, [
      { type: 'activate', hotspot: 'landlord' },
      { type: 'trigger', character: 'landlord', trigger: 'let-felix-in' },
      { type: 'leave' },
      { type: 'activate', hotspot: 'paws-door' },
      { type: 'activate', hotspot: 'bed' },
    ]);
    expect(letIn.state.flags['rentchie-let-in']).toBe(true);
    expect(letIn.state.room).toBe('paws-room');
    expect(said(letIn.events)).toEqual(expect.arrayContaining(linesOf(having(bed, { act: '3' }, { not: { goal: 'clear-name' } }))));
    expect(content.rooms['paws-room']!.hotspots.map((h) => h.id)).not.toContain('landlord');

    // From then on the pin goes straight up to the room.
    const again = play({ ...letIn.state, room: 'map' }, [{ type: 'activate', hotspot: 'paws-room' }]);
    expect(again.state.room).toBe('paws-room');
  });

  it("Act 3: Lionel's museum is only there while Paws is a wanted cat", () => {
    const museum = ['landlord', 'museum-rope', 'museum-banner', 'museum-case', 'gift-shop'];
    const shown = (over: Partial<GameState>) => {
      const state: GameState = { ...newGame(content), room: 'gutter-lobby', ...over };
      return content.rooms['gutter-lobby']!.hotspots.filter((h) => museum.includes(h.id) && isPresent(content, state, h)).map((h) => h.id);
    };
    expect(shown({ act: '2' })).toEqual([]);
    expect(shown({ act: '3' }).sort()).toEqual([...museum].sort());
    expect(shown({ act: '3', goals: ['clear-name'] })).toEqual([]);
  });

  it('Act 3: Photo Booth snaps 3 document photos with Starchy & Husk, then Baa-nksy forges 3 backstage passes', () => {
    const boothStart: GameState = {
      ...newGame(content),
      act: '3',
      room: 'photo-booth',
      inventory: { carried: ['incognito-glasses', 'backstage-pass'], pickedUp: ['backstage-pass'] },
      worn: ['incognito-glasses'],
      addedGoals: ['get-pass'],
      flags: { 'back-in-punland': true },
    };
    const snapped = play(boothStart, [{ type: 'activate', hotspot: 'camera' }]);
    expect(snapped.state.inventory.carried).toContain('booth-photo');
    expect(said(snapped.events)).toEqual(expect.arrayContaining(linesOf(having(hotspotIn(content, 'photo-booth', 'camera').interactions, { give: 'booth-photo' }))));

    // Self-combining backstage-pass + booth-photo no longer forges the pass; Baa-nksy in the alley must forge all 3.
    const alleyState: GameState = { ...snapped.state, room: 'alley', at: { ...content.rooms.alley!.start } };
    const forged = play(alleyState, [
      { type: 'select', item: 'booth-photo' },
      { type: 'activate', hotspot: 'baa-nksy' },
    ]);
    expect(forged.state.flags['pass-forged']).toBe(true);
    expect(forged.state.flags['pass-photo']).toBe(true);
    expect(forged.state.goals).toContain('get-pass');
    expect(forged.state.inventory.carried).not.toContain('booth-photo');
  });

  it('Act 2 & 3: Rent-chie Security Room back-door heist -> CCTV rehearsal loop -> Act 3 looping CCTV alibi', () => {
    const start: GameState = {
      ...newGame(content),
      act: '2',
      room: 'paws-room',
      addedGoals: ['star-act2', 'prime-slot', 'big-image'],
      flags: { 'room-rented': true },
    };
    const looks0 = start.stats.looks ?? 0;

    // Step out into Rent-chie's building lobby: fortress front door blocks, the plain back door down the side passage walks straight in!
    const inSec = play(start, [
      { type: 'activate', hotspot: 'door' },
      { type: 'activate', hotspot: 'security-front' },
      { type: 'activate', hotspot: 'security-back' },
      { type: 'activate', hotspot: 'security-back' },
    ]);
    expect(inSec.state.room).toBe('security-room');
    expect(inSec.state.flags['security-room-entered']).toBe(true);
    const unlocked = having(hotspotIn(content, 'gutter-passage', 'security-back').interactions, { set: 'security-room-entered' });
    expect(said(inSec.events)).toEqual(expect.arrayContaining(linesOf(unlocked)));

    // He sees it's his own room first, then takes the monitor, and only then says why.
    const taken = play(inSec.state, [{ type: 'activate', hotspot: 'paws-monitor' }]);
    const [sawLine, whyLine] = linesOf(having(hotspotIn(content, 'security-room', 'paws-monitor').interactions, { give: 'cctv-monitor' }));
    const beat = (find: (e: (typeof taken.events)[number]) => boolean) => taken.events.findIndex(find);
    const saw = beat((e) => e.type === 'said' && e.line === sawLine);
    const took = beat((e) => e.type === 'itemAdded' && e.item === 'cctv-monitor');
    const why = beat((e) => e.type === 'said' && e.line === whyLine);
    expect(saw).toBeGreaterThanOrEqual(0);
    expect(took).toBeGreaterThan(saw);
    expect(why).toBeGreaterThan(took);

    // Steal Flat 4's CCTV monitor, return to paws-room, plug into corner CCTV camera, rehearse on video!
    const rehearsed = play(inSec.state, [
      { type: 'activate', hotspot: 'paws-monitor' },
      { type: 'activate', hotspot: 'door' },
      { type: 'activate', hotspot: 'lobby' },
      { type: 'activate', hotspot: 'paws-door' },
      { type: 'select', item: 'cctv-monitor' },
      { type: 'activate', hotspot: 'cctv-camera' },
      { type: 'activate', hotspot: 'cctv-monitor-live' },
    ]);
    expect(rehearsed.state.room).toBe('paws-room');
    expect(rehearsed.state.flags['cctv-installed']).toBe(true);
    expect(rehearsed.state.flags['rehearsal-video-recorded']).toBe(true);
    expect((rehearsed.state.stats.looks ?? 0)).toBeGreaterThan(looks0);

    // Act 3: once Rent-chie lets Felix past the rope, watching the looping CCTV monitor yields alibi-tape!
    const act3Flat: GameState = {
      ...rehearsed.state,
      act: '3',
      room: 'paws-room',
      inventory: { carried: ['incognito-glasses', 'map'], pickedUp: ['incognito-glasses'] },
      worn: ['incognito-glasses'],
      flags: { ...rehearsed.state.flags, 'rentchie-tour-seen': true, 'rentchie-let-in': true },
    };
    const alibi = play(act3Flat, [{ type: 'activate', hotspot: 'cctv-monitor-act3' }]);
    expect(alibi.state.inventory.carried).toContain('alibi-tape');
    expect(alibi.state.flags['clue-alibi']).toBe(true);
    const loop = having(hotspotIn(content, 'paws-room', 'cctv-monitor-act3').interactions, { give: 'alibi-tape' });
    expect(said(alibi.events)).toEqual(linesOf(loop));
  });
});
