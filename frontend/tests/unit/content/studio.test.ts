import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, newGame } from '../../../src/domain';
import { allHold, apply, offers } from '../../../src/rules';

// Act 4, The Studio (the sold-out ending): the Colonel is talked to in an AI chat whose offers
// are "Yes, I'm ready" (the jingle), "Later" and showing him the broken contract (quit).
const content = loadContent();

function inStudio(carried: string[], talking = true): GameState {
  const game = newGame(content);
  return {
    ...game,
    act: '4-studio',
    room: 'studio',
    goals: [],
    band: [],
    ...(talking && { talking: 'colonel' }),
    flags: { ...game.flags, 'sold-out': true, 'ending-intro': true },
    inventory: { carried, pickedUp: [] },
  };
}

/** What the player reads on the Colonel's deal `id`, and on showing him an item. */
const say = (id: string) => content.characters.colonel!.deals!.find((d) => d.id === id)!.say;
const show = (item: string) => `Show: ${content.items[item]!.name}`;

const texts = (state: GameState) =>
  offers(content, state, 'colonel').map((o) => ('text' in o ? o.text : `Show: ${'name' in o ? o.name : ''}`));

describe('the studio in Act 4', () => {
  it('offers to sing, later, and the contract, in the chat with the Colonel', () => {
    expect(texts(inStudio(['pike-contract']))).toEqual(
      expect.arrayContaining([say('sing-jingle'), say('later'), show('pike-contract')]),
    );
  });

  it('tears the contract from the bag into the broken contract, which quits when shown', () => {
    const torn = apply(content, inStudio(['pike-contract'], false), { type: 'useItem', item: 'pike-contract' }).state;
    expect(torn.inventory.carried).toEqual(['torn-contract']);
    expect(texts(torn)).toContain(show('torn-contract'));
    let quit = apply(content, { ...torn, talking: 'colonel' }, { type: 'offer', character: 'colonel', item: 'torn-contract' }).state;
    for (let i = 0; i < 20 && quit.act === '4-studio'; i++) quit = apply(content, quit, { type: 'tick', dtMs: 5000 }).state;
    expect(quit.act).toBe('4-home');
  });

  it('gives a broken contract back, as the Colonel is talked to, to a player who tore it up before', () => {
    const lost = inStudio([], false);
    const colonel = content.rooms.studio!.hotspots.find((h) => h.id === 'colonel')!;
    const talk = colonel.interactions.find((i) => i.verb === 'talk' && allHold(content, lost, i.when));
    expect(talk?.effects).toEqual(expect.arrayContaining([{ give: 'torn-contract' }, { talk: 'colonel' }]));
    const kept = colonel.interactions.find((i) => i.verb === 'talk' && allHold(content, inStudio(['pike-contract'], false), i.when));
    expect(kept?.effects).toEqual([{ talk: 'colonel' }]);
  });

  it('goes to the jingle ending on "Yes, I\'m ready", Paws stepping into the booth', () => {
    let sung = apply(content, inStudio(['pike-contract']), {
      type: 'offer',
      character: 'colonel',
      deal: 'sing-jingle',
      action: 'give',
    }).state;
    for (let i = 0; i < 40 && sung.act === '4-studio'; i++) sung = apply(content, sung, { type: 'tick', dtMs: 1000 }).state;
    expect(sung.act).toBe('4-jingle');
  });

  // Alex 2026-12-15: singing is a click on the vocal booth, not only a chat chip.
  it('sings the jingle from the vocal booth when the booth is clicked', () => {
    let state = apply(content, inStudio(['pike-contract'], false), { type: 'activate', hotspot: 'booth' }).state;
    let inBooth = false;
    for (let i = 0; i < 80 && state.act === '4-studio'; i++) {
      state = apply(content, state, { type: 'tick', dtMs: 500 }).state;
      if (state.at.y < -4) inBooth = true;
    }
    expect(inBooth).toBe(true);
    expect(state.flags['signed-jingle']).toBe(true);
    expect(state.act).toBe('4-jingle');
  });
});
