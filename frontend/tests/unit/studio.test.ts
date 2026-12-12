import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type GameState, newGame } from '../../src/domain';
import { allHold, apply, offers } from '../../src/rules';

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

const texts = (state: GameState) =>
  offers(content, state, 'colonel').map((o) => ('text' in o ? o.text : `Show: ${'name' in o ? o.name : ''}`));

describe('the studio in Act 4', () => {
  it('offers to sing, later, and the contract, in the chat with the Colonel', () => {
    expect(texts(inStudio(['pike-contract']))).toEqual(
      expect.arrayContaining(["Say: Yes, I'm ready.", 'Say: Later.', "Show: The Colonel's contract"]),
    );
  });

  it('tears the contract from the bag into the broken contract, which quits when shown', () => {
    const torn = apply(content, inStudio(['pike-contract'], false), { type: 'useItem', item: 'pike-contract' }).state;
    expect(torn.inventory.carried).toEqual(['torn-contract']);
    expect(texts(torn)).toContain('Show: Broken contract');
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

  it('goes to the jingle ending on "Yes, I\'m ready"', () => {
    const sung = apply(content, inStudio(['pike-contract']), {
      type: 'offer',
      character: 'colonel',
      deal: 'sing-jingle',
      action: 'give',
    }).state;
    expect(sung.act).toBe('4-jingle');
  });
});
