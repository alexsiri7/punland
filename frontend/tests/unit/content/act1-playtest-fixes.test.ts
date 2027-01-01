import { describe, expect, it } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { type Command, type GameState, newGame } from '../../../src/domain';
import { offerEcho } from '../../../src/presentation/ui/dialogue';
import { createHotspotReveal } from '../../../src/presentation/ui/reveal';
import { apply, offers, openQuestions } from '../../../src/rules/apply';

const content = loadContent();

function play(state: GameState, commands: readonly Command[]): GameState {
  for (const command of commands) {
    let step = apply(content, state, command);
    for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    }
    state = step.state;
  }
  return state;
}

describe('Act 1 & Act 3 playtest fixes', () => {
  it('Eye reveal badges show stranger label instead of leaking unintroduced character names', () => {
    const state: GameState = {
      ...newGame(content),
      room: 'co-op',
      act: '1',
    };
    const session = new GameSession(content, state, { save: async () => {} });
    const renderer = {
      hotspotBounds: () => ({ x: 200, y: 200, width: 80, height: 140 }),
    };
    const reveal = createHotspotReveal(document, session, renderer);
    document.body.append(reveal.button, reveal.element, reveal.beacon);
    try {
      reveal.button.click();
      const labels = [...reveal.element.querySelectorAll('.hotspot-reveal-badge')].map((el) => el.textContent);
      for (const id of ['landlord', 'henny-lennox', 'egg-sheeran']) expect(labels, id).not.toContain(content.characters[id]!.name);
      expect(labels).toContain(content.characters.landlord!.stranger);
    } finally {
      reveal.destroy();
      reveal.button.remove();
      reveal.element.remove();
      reveal.beacon.remove();
    }
  });

  it('where-string and prove-local stay closed until their crow conditions are actually shown', () => {
    const talkedOnly: GameState = {
      ...newGame(content),
      act: '1',
      room: 'pub',
      flags: { 'talked-sheryl-caw': true, 'talked-third-crow': true },
    };
    const openIds = openQuestions(content, talkedOnly).map((q) => q.id);
    expect(openIds).not.toContain('where-string');
    expect(openIds).not.toContain('prove-local');

    const shown: GameState = {
      ...talkedOnly,
      addedGoals: [
        ...talkedOnly.addedGoals,
        'become-star',
        'play-crows',
        'convince-sheryl',
        'fix-guitar',
        'convince-russell',
        'lives-here',
      ],
    };
    const shownIds = openQuestions(content, shown).map((q) => q.id);
    expect(shownIds).toContain('where-string');
    expect(shownIds).toContain('prove-local');
  });

  it('offers() deduplicates Bartender hint offers when a knowledge/referral offer already covers that goal', () => {
    const state: GameState = {
      ...newGame(content),
      act: '1',
      room: 'pub',
      steps: 20,
      flags: { 'crows-explained': true, 'job-offered': true, 'milk-served': true },
      addedGoals: ['become-star', 'play-crows', 'convince-russell', 'get-job', 'do-chores', 'connect-amps'],
      stamps: { shown: { 'connect-amps': { step: 0, day: 0, week: 0 } }, flags: {}, talked: {}, stated: {} },
      hintAsks: { 'connect-amps': 3 },
    };
    const list = offers(content, state, 'bartender');
    const connectAmpOffers = list.filter(
      (o) => (o.kind === 'hint' && o.target === 'connect-amps') || (o.kind === 'say' && o.trigger === 'answer-amp-manual-lead'),
    );
    expect(connectAmpOffers.length).toBe(1);
  });

  it('offerEcho formats ask and show offers cleanly without robotic prefixes', () => {
    expect(offerEcho({ kind: 'ask', trigger: 'serve-milk', item: 'glass-of-milk', name: 'Glass of milk' })).toBe(
      'Could I have glass of milk?',
    );
    expect(offerEcho({ kind: 'show', item: 'guitar', name: 'Guitar' })).toBe('(Shows: Guitar)');
    expect(offerEcho({ kind: 'say', trigger: 'x', text: 'Is there any work going here?' })).toBe(
      'Is there any work going here?',
    );
  });

  it('using Guitar on Busking pitch in Act 1 jams with Bob Marrow and grants herbs, once he has a busking permit', () => {
    const state: GameState = {
      ...newGame(content),
      act: '1',
      room: 'high-street',
      inventory: { carried: ['guitar'], pickedUp: ['guitar'] },
    };
    const busk: Command[] = [
      { type: 'select', item: 'guitar' },
      { type: 'activate', hotspot: 'busking-pitch' },
    ];
    // Without one, Bob marks City Hall on the map, where they are to be had.
    const refused = play(state, busk);
    expect(refused.inventory.carried).not.toContain('herbs');
    expect(refused.flags['mayor-lead']).toBe(true);
    const next = play({ ...state, inventory: { ...state.inventory, carried: ['guitar', 'busking-permit'] } }, busk);
    expect(next.inventory.carried).toContain('herbs');
    expect(next.flags['busked-with-bob']).toBe(true);
  });

  it('trying the Busking pitch before the guitar is mended has Bob Marrow tell the cat about the permit', () => {
    const start: GameState = { ...newGame(content), act: '1', room: 'high-street' };
    const pitch: Command = { type: 'activate', hotspot: 'busking-pitch' };
    const bobSays = (state: GameState, commands: readonly Command[]) => {
      const lines: string[] = [];
      const step = (command: Command) => {
        const result = apply(content, state, command);
        state = result.state;
        for (const event of result.events) if (event.type === 'said' && event.by === 'bob-marrow') lines.push(event.line);
      };
      for (const command of commands) {
        step(command);
        for (let i = 0; i < 2000 && (state.walk || state.cue); i++) step({ type: 'tick', dtMs: 50 });
      }
      return { state, lines: lines.join(' ') };
    };
    for (const busk of [[pitch], [{ type: 'select', item: 'broken-guitar' }, pitch]] as Command[][]) {
      const told = bobSays(start, busk);
      expect(told.lines).toMatch(/busking permit from City Hall/);
      expect(told.state.flags['mayor-lead']).toBe(true);
      expect(bobSays(told.state, busk).lines).toMatch(/still need that busking permit/);
    }
    // With the permit, only the guitar is missing, and Bob has nothing to add.
    const permitted: GameState = {
      ...start,
      inventory: { ...start.inventory, carried: [...start.inventory.carried, 'busking-permit'] },
    };
    expect(bobSays(permitted, [pitch]).lines).toBe('');
  });

  it('Act 3 holding-pen clearance cutscene reaches clear-name and unlocks the stage even if get-pass was skipped', () => {
    const afterRescue: GameState = {
      ...newGame(content),
      act: '3',
      room: 'bathroom',
      goals: [
        'find-out',
        'meet-detectives',
        'leave-home',
        'meet-at-station',
        'get-keys',
        'find-suspect',
        'find-motive',
        'question-band',
        'talk-case',
        'go-to-show',
        'rescue-song-master',
      ],
      flags: { 'sm-freed': true },
    };
    const back = content.rooms['bathroom']!.hotspots.find((h) =>
      h.interactions.some((i) => i.effects.some((e) => 'goTo' in e && e.goTo === 'holding-pen')),
    )!;
    const settled = play(afterRescue, [{ type: 'activate', hotspot: back.id }]);
    expect(settled.room).toBe('holding-pen');
    expect(settled.flags['act3-cleared']).toBe(true);
    expect(settled.goals).toContain('clear-name');
    expect(settled.addedGoals).toContain('play-prime-slot');
  });
});
