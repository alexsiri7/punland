// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import {
  type Command,
  COMPLAINTS_SOLVED_LINES,
  evaluateArticleChecklist,
  type GameEvent,
  type GameState,
  isCopInWindow,
  newGame,
  placeOf,
  type RoomId,
  statValue,
} from '../../../src/domain';
import { apply, isPresent } from '../../../src/rules';
import { asPlayed, hotspotIn, linesOf } from './files';

const content = loadContent();

function play(state: GameState, commands: readonly Command[]) {
  const events: GameEvent[] = [];
  const said: string[] = [];
  const take = (step: { state: GameState; events: GameEvent[] }) => {
    events.push(...step.events);
    for (const e of step.events) if (e.type === 'said') said.push(e.line);
    state = step.state;
  };
  for (const command of commands) {
    take(apply(content, state, command));
    for (let i = 0; (state.walk || state.cue) && i < 4000; i++) {
      take(apply(content, state, { type: 'tick', dtMs: 50 }));
    }
  }
  return { state, events, said };
}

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
    addedGoals: ['prime-slot', 'make-page', 'write-song', 'big-image', 'recruit-one', 'sate-influencers', 'top-charts'],
    visited: [...new Set([...base.visited, room])],
    ...more,
    flags: { ...base.flags, 'online-open': true, 'page-made': true, 'billy-list': true, ...more.flags },
  };
}

function moveRoom(state: GameState, room: string): GameState {
  return {
    ...state,
    room: room as RoomId,
    at: { ...content.rooms[room]!.start },
    visited: [...new Set([...state.visited, room])],
  };
}

const go = (hotspot: string): Command => ({ type: 'activate', hotspot });
const useOn = (item: string, hotspot: string): Command[] => [{ type: 'select', item }, { type: 'activate', hotspot }];
const answerByEffect = (state: GameState, match: (effects: readonly object[]) => boolean): Command => {
  const option = state.prompting?.options.findIndex((o) => match(o.effects)) ?? -1;
  expect(option).toBeGreaterThanOrEqual(0);
  return { type: 'answer', option };
};

describe('Act 2 Tier-3 single-shot (+250) pun side quests', () => {
  describe('1. Lyrics (+250) — "Find a warm and moving voice" (verse-right)', () => {
    const completeVerse = (start: GameState) => {
      const opened = play(start, [go('complaints')]);
      expect(opened.state.complaintsBoard).toBeDefined();
      return play(opened.state, [{ type: 'solveComplaintsBoard', slots: ['flat-2', 'flat-3', 'flat-5'] }]);
    };

    it('awards +250 lyrics, sets verse-right, references the boiler pun, and ticks off item 1', () => {
      const start = act2('gutter-lobby');
      const { state, said } = completeVerse(start);
      expect(state.flags['verse-right']).toBe(true);
      expect(state.flags['complaints-sung']).toBe(true);
      expect(state.flags['pinned-flat-2']).toBe(true);
      expect(state.flags['pinned-flat-3']).toBe(true);
      expect(state.flags['pinned-flat-5']).toBe(true);
      expect(statValue(content, state, 'lyrics') - statValue(content, start, 'lyrics')).toBe(250);
      expect(said).toEqual(COMPLAINTS_SOLVED_LINES);

      const checklist = evaluateArticleChecklist(content, state);
      expect(checklist[0]).toMatchObject({ id: 'voice', checked: true, completion: 'pun' });
    });

    it('does not set verse-right or check off the article if an unsolved arrangement is submitted', () => {
      const opened = play(act2('gutter-lobby'), [go('complaints')]).state;
      const tried = play(opened, [{ type: 'solveComplaintsBoard', slots: ['flat-2', 'flat-3', 'flat-6'] }]).state;
      expect(tried.complaintsBoard).toBeDefined();
      expect(tried.flags['verse-right']).toBeUndefined();
      expect(evaluateArticleChecklist(content, tried)[0]!.checked).toBe(false);
    });
  });

  describe('2. Star Energy (+250) — "Create a big image for yourself" (baanksy-mural)', () => {
    function winLookout(start: GameState): GameState {
      let state = play(start, [go('baa-nksy-act2')]).state;
      const accept = answerByEffect(state, (effects) => effects.some((e) => 'lookout' in e));
      state = play(state, [accept]).state;
      expect(state.lookout).toBeDefined();
      let alerted = false;
      for (let i = 0; i < 300 && state.lookout; i++) {
        if (!alerted && isCopInWindow(state.lookout)) {
          state = apply(content, state, { type: 'lookoutAlert' }).state;
          alerted = true;
        }
        state = apply(content, state, { type: 'tick', dtMs: 100 }).state;
      }
      expect(alerted).toBe(true);
      expect(state.lookout).toBeUndefined();
      for (let i = 0; (state.walk || state.cue) && i < 4000; i++) {
        state = apply(content, state, { type: 'tick', dtMs: 50 }).state;
      }
      return state;
    }

    it('opens the map-view lookout puzzle and awards +250 looks when warning Baa-nksy on time', () => {
      const start = act2('alley');
      const state = winLookout(start);
      expect(state.flags['portrait-painted']).toBe(true);
      expect(state.flags['baanksy-mural']).toBe(true);
      expect(statValue(content, state, 'looks') - statValue(content, start, 'looks')).toBe(250);
      expect(evaluateArticleChecklist(content, state)[1]).toMatchObject({ id: 'image', checked: true, completion: 'pun' });
    });

    it('does not let spray-can bypass lookout duty on Baa-nksy', () => {
      const start = act2('alley', {
        inventory: { carried: ['spray-can'], pickedUp: [] },
      });
      const { state } = play(start, useOn('spray-can', 'baa-nksy-act2'));
      expect(state.flags['baanksy-mural']).toBeUndefined();
      expect(state.flags['portrait-painted']).toBeUndefined();
      expect(state.inventory.carried).toContain('spray-can');
      expect(evaluateArticleChecklist(content, state)[1]!.checked).toBe(false);
    });

    it('preserves Act 3 Baa-nksy backstage pass forging', () => {
      const act3Alley: GameState = {
        ...newGame(content),
        act: '3',
        room: 'alley' as RoomId,
        at: { ...content.rooms.alley!.start },
        inventory: { carried: ['incognito-glasses', 'backstage-pass', 'booth-photo'], pickedUp: [] },
      };
      const { state } = play(act3Alley, useOn('backstage-pass', 'baa-nksy'));
      expect(state.flags['pass-forged']).toBe(true);
      expect(state.goals).toContain('get-pass');
    });
  });

  describe('3. Music Quality (+250) — "Hatch a golden lineup" (golden-egg-band)', () => {
    it('names golden-egg as Golden pumpkin using object/golden-pumpkin, combines in either order, and does not spray the Act 1 egg', () => {
      expect(content.items['spray-can']?.name).toBeTruthy();
      expect(content.items['golden-egg']?.name).toBe('Golden pumpkin');
      expect(content.items['golden-egg']?.model).toBe('object/golden-pumpkin');

      const withPumpkin = act2('co-op', {
        inventory: { carried: ['spray-can', 'pumpkin'], pickedUp: [] },
      });
      const fwd = play(withPumpkin, [{ type: 'combine', item: 'spray-can', on: 'pumpkin' }]).state;
      expect(fwd.inventory.carried).toContain('golden-egg');
      expect(fwd.inventory.carried).toContain('spray-can');
      expect(fwd.inventory.carried).not.toContain('pumpkin');

      const rev = play(withPumpkin, [{ type: 'combine', item: 'pumpkin', on: 'spray-can' }]).state;
      expect(rev.inventory.carried).toContain('golden-egg');
      expect(rev.inventory.carried).toContain('spray-can');
      expect(rev.inventory.carried).not.toContain('pumpkin');

      // Fresh egg is for Act 1's omelette and cannot be spray-painted into a golden egg.
      const withEgg = act2('co-op', {
        inventory: { carried: ['spray-can', 'egg'], pickedUp: [] },
      });
      const eggFwd = play(withEgg, [{ type: 'combine', item: 'spray-can', on: 'egg' }]).state;
      expect(eggFwd.inventory.carried).not.toContain('golden-egg');
      expect(eggFwd.inventory.carried).toContain('egg');
      const eggRev = play(withEgg, [{ type: 'combine', item: 'egg', on: 'spray-can' }]).state;
      expect(eggRev.inventory.carried).not.toContain('golden-egg');
      expect(eggRev.inventory.carried).toContain('egg');
    });

    it('redirects to the altar without taking Golden pumpkin when offered directly to any Co-op hen', () => {
      for (const hen of ['henny-lennox', 'egg-sheeran', 'eggy-pop', 'cluck-berry', 'broody-mars'] as const) {
        const start = act2('co-op', {
          inventory: { carried: ['golden-egg'], pickedUp: [] },
        });
        const { state, said } = play(start, useOn('golden-egg', hen));
        expect(state.inventory.carried, hen).toContain('golden-egg');
        expect(state.flags['altar-pumpkin-placed'], hen).toBeUndefined();
        expect(state.flags['golden-egg-band'], hen).toBeUndefined();
        expect(state.goals, hen).not.toContain('recruit-one');
        expect(isPresent(content, state, hotspotIn(content, 'co-op', 'altar-pumpkin')), hen).toBe(false);
        expect(said.join(' '), hen).toMatch(/altar/i);
      }
    });

    it('places Golden pumpkin onto the altar cradle, shows altar-pumpkin before hens walk out, recruits the band, and leaves shoppers confused', () => {
      const start = act2('co-op', {
        inventory: { carried: ['spray-can'], pickedUp: [] },
      });
      const picked = play(start, [go('produce')]).state;
      expect(picked.inventory.carried).toContain('pumpkin');

      const gilded = play(picked, [{ type: 'combine', item: 'spray-can', on: 'pumpkin' }]).state;
      expect(gilded.inventory.carried).toContain('golden-egg');
      expect(isPresent(content, gilded, hotspotIn(content, 'co-op', 'altar-pumpkin'))).toBe(false);

      const { state, said, events } = play(gilded, useOn('golden-egg', 'altar'));
      expect(state.inventory.carried).not.toContain('golden-egg');
      expect(state.flags['altar-pumpkin-placed']).toBe(true);
      expect(state.flags['golden-egg-band']).toBe(true);
      expect(state.goals).toContain('recruit-one');
      expect(isPresent(content, state, hotspotIn(content, 'co-op', 'altar-pumpkin'))).toBe(true);

      const pumpkinShownIdx = events.findIndex((e) => e.type === 'hotspotShown' && e.hotspot === 'altar-pumpkin');
      const henHiddenIdx = events.findIndex((e) => e.type === 'hotspotHidden' && e.hotspot === 'henny-lennox');
      expect(pumpkinShownIdx).toBeGreaterThanOrEqual(0);
      expect(henHiddenIdx).toBeGreaterThan(pumpkinShownIdx);

      const give = hotspotIn(content, 'co-op', 'altar').interactions.find((i) => i.item === 'golden-egg')!;
      expect(said).toEqual(expect.arrayContaining(linesOf(give).map((line) => expect.stringMatching(asPlayed(line)))));

      // All 5 hens walked out through the door and are absent for the rest of Act 2.
      for (const hen of ['henny-lennox', 'egg-sheeran', 'eggy-pop', 'cluck-berry', 'broody-mars']) {
        expect(events.some((e) => e.type === 'wentThrough' && e.who === hen && e.door === 'door' && e.way === 'out')).toBe(true);
        expect(isPresent(content, state, hotspotIn(content, 'co-op', hen))).toBe(false);
      }

      // Hens are back in Act 3 for interviews (after leaving and returning, clearing `away`).
      const act3 = { ...state, act: '3' as const, away: [] };
      for (const hen of ['henny-lennox', 'egg-sheeran', 'eggy-pop', 'cluck-berry', 'broody-mars']) {
        expect(isPresent(content, act3, hotspotIn(content, 'co-op', hen))).toBe(true);
      }

      expect(state.band).toEqual([
        { character: 'egg-sheeran', instrument: 'rhythm-guitar' },
        { character: 'eggy-pop', instrument: 'drums' },
        { character: 'cluck-berry', instrument: 'bass' },
        { character: 'henny-lennox', instrument: 'piano' },
      ]);
      expect(statValue(content, state, 'musicians')).toBe(4);
      expect(statValue(content, state, 'music-quality') - statValue(content, start, 'music-quality')).toBeGreaterThanOrEqual(250);
      expect(evaluateArticleChecklist(content, state)[2]).toMatchObject({ id: 'lineup', checked: true, completion: 'pun' });
    });

    it('keeps Co-op hens out of Greenroom Park and posts the Golden Egg Goose notice on the board', () => {
      for (const hen of ['henny-lennox', 'egg-sheeran', 'eggy-pop', 'cluck-berry', 'broody-mars']) {
        expect(content.rooms.greenroom!.hotspots.some((h) => h.id === hen)).toBe(false);
      }
      const { said } = play(act2('greenroom'), [go('noticeboard')]);
      expect(said.join(' ')).toMatch(/GOLDEN EGG GOOSE/i);
    });
  });

  describe('4. Online Presence (+250) — "Sate the influencers\' hunger" (influencers-fed)', () => {
    it('requires both showing Kim the hot-dog flyer and rehearsing downstairs in the pub before reposting', () => {
      const start = act2('trending', {
        inventory: { carried: ['hot-dog-flyer'], pickedUp: [] },
      });
      const afterTrending = play(start, [
        go('kim-kar-dachshund'),
        { type: 'offer', character: 'kim-kar-dachshund', item: 'hot-dog-flyer' },
      ]).state;
      expect(afterTrending.flags['kim-coming']).toBe(true);
      expect(afterTrending.flags['influencers-fed']).toBeUndefined();
      expect(statValue(content, afterTrending, 'online-presence') - statValue(content, start, 'online-presence')).toBe(0);
      expect(evaluateArticleChecklist(content, afterTrending)[3]!.checked).toBe(false);

      const basement: GameState = {
        ...moveRoom(afterTrending, 'holding-pen'),
        band: [{ character: 'bob-marrow', instrument: 'guitar' }],
        flags: { ...afterTrending.flags, 'basement-rehearsals': true, 'crows-agreed': true, 'bartender-upstairs': true },
      };
      const asked = play(basement, [go('stage-dark')]).state;
      const rehearse = answerByEffect(asked, (effects) => effects.length > 0);
      const { state } = play(asked, [rehearse]);
      expect(state.flags['kim-filmed']).toBe(true);
      expect(state.flags['influencers-fed']).toBe(true);
      expect(statValue(content, state, 'online-presence') - statValue(content, basement, 'online-presence')).toBeGreaterThanOrEqual(250);
      expect(statValue(content, state, 'followers') - statValue(content, basement, 'followers')).toBeGreaterThanOrEqual(250);
      expect(evaluateArticleChecklist(content, state)[3]).toMatchObject({ id: 'influencers', checked: true, completion: 'pun' });
    });

    it.each(['omelette-pan', 'sardine-tin', 'cheese', 'pumpkin', 'glass-of-milk', 'milk-bottle'] as const)(
      'does not let raw food (%s) shortcut Kim on Trending',
      (foodItem) => {
        const start = act2('trending', {
          inventory: { carried: [foodItem], pickedUp: [] },
        });
        const { state } = play(start, useOn(foodItem, 'kim-kar-dachshund'));
        expect(state.flags['influencers-fed']).toBeUndefined();
        expect(state.inventory.carried).toContain(foodItem);
        expect(statValue(content, state, 'online-presence') - statValue(content, start, 'online-presence')).toBe(0);
      },
    );
  });

  describe('Completing all 4 Tier-3 pun side quests together', () => {
    it('ticks off all 4 items on Billy\'s article and booms the player straight past #1 on The Punland Charts', () => {
      let state = act2('gutter-lobby', {
        inventory: { carried: ['spray-can'], pickedUp: [] },
      });

      // 1. Lyrics (+250): Complaints wall corkboard verse
      state = play(state, [go('complaints')]).state;
      state = play(state, [{ type: 'solveComplaintsBoard', slots: ['flat-2', 'flat-3', 'flat-5'] }]).state;

      // 2. Star Energy (+250): Baa-nksy map-view lookout (spray-can kept!)
      state = moveRoom(state, 'alley');
      state = play(state, [go('baa-nksy-act2')]).state;
      state = play(state, [answerByEffect(state, (effects) => effects.some((e) => 'lookout' in e))]).state;
      let warned = false;
      for (let i = 0; i < 300 && state.lookout; i++) {
        if (!warned && isCopInWindow(state.lookout)) {
          state = apply(content, state, { type: 'lookoutAlert' }).state;
          warned = true;
        }
        state = apply(content, state, { type: 'tick', dtMs: 100 }).state;
      }
      for (let i = 0; (state.walk || state.cue) && i < 4000; i++) {
        state = apply(content, state, { type: 'tick', dtMs: 50 }).state;
      }
      expect(state.inventory.carried).toContain('spray-can');

      // 3. Music Quality (+250): Paint Co-op pumpkin gold -> Golden pumpkin -> altar walkout
      state = moveRoom(state, 'co-op');
      state = play(state, [go('produce')]).state;
      state = play(state, [{ type: 'combine', item: 'spray-can', on: 'pumpkin' }]).state;
      state = play(state, useOn('golden-egg', 'altar')).state;

      // 4. Online Presence (+250): Grab hot-dog flyer -> Kim on Trending -> rehearse downstairs
      state = moveRoom(state, 'kitchen');
      state = play(state, [go('hot-dog-flyer')]).state;
      state = moveRoom(state, 'trending');
      state = play(state, [
        go('kim-kar-dachshund'),
        { type: 'offer', character: 'kim-kar-dachshund', item: 'hot-dog-flyer' },
      ]).state;
      state = {
        ...moveRoom(state, 'holding-pen'),
        flags: { ...state.flags, 'basement-rehearsals': true, 'crows-agreed': true, 'bartender-upstairs': true },
      };
      state = play(state, [go('stage-dark')]).state;
      state = play(state, [answerByEffect(state, (effects) => effects.length > 0)]).state;

      // All 4 items on Billy's article are checked off via the pun path!
      const checklist = evaluateArticleChecklist(content, state);
      expect(checklist.every((item) => item.checked && item.completion === 'pun')).toBe(true);
      // And all 4 Act 2 Billy objectives are reached in sync!
      for (const goalId of ['write-song', 'big-image', 'recruit-one', 'sate-influencers']) {
        expect(state.goals, goalId).toContain(goalId);
      }

      // Total score exceeds #1 (Hare Styles at 950) and Bark Anthony (925) -> Rank #1!
      expect(statValue(content, state, 'score')).toBeGreaterThan(950);
      expect(placeOf(content, state, content.rankings.charts!, (e) => e.player === true)).toBe(1);
    });
  });
});
