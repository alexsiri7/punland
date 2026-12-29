// Dev-site report cmy463y6j (Alex 2026-12-26): no option with the fox was about the Co-op banning foxes,
// as the questions anyone in town answers took every place.
import { describe, expect, it } from 'vitest';
import { type ActId, type GameState, type WrittenChats, newGame } from '../../../src/domain';
import { loadContent } from '../../../src/content';
import { offers } from '../../../src/rules';
import { writtenChats } from '../../../src/app/writtenChats';
import { MAX_SUGGESTIONS, suggested } from '../../../src/presentation/ui/dialogue';
import shipped from '../../../src/content/chats.json';
import type { DialogueBackend } from '../../../src/presentation/ui';

const content = loadContent();
const online = { turn: async () => null } as unknown as DialogueBackend;

describe('Talking to the fox while the NO FOXES sign is up', () => {
  it('offers a question about the Co-op among the town\'s questions', async () => {
    // The report's save: its seed picks who in town knows what.
    const state: GameState = {
      ...newGame(content),
      act: '1' as ActId,
      weekSeed: 763172736,
      flags: { arrived: true, 'job-offered': true, 'chef-briefed': true, 'busked-with-bob': true, 'bowl-butter': true, 'crows-explained': true },
      room: 'high-street',
      talking: 'pub-regular-fox',
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'own-song', 'lives-here', 'get-approval', 'get-job', 'do-chores', 'connect-amps', 'clean-bathroom', 'cook-for-chef', 'fix-guitar', 'shop-mend', 'new-string', 'get-address', 'working-guitar'],
      goals: ['arrival', 'go-crows', 'meet-crows', 'new-string', 'shop-mend', 'fix-guitar'],
      known: ['crows-named', 'crows-pub', 'lessons-lead', 'sm-gives-lessons', 'gordon-wants-omelette', 'gordon-has-cheese', 'strings-sold-out', 'bob-grows-herbs', 'landlord-coop', 'landlord-own'] as unknown as NonNullable<GameState['known']>,
      steps: 26,
    };
    const session = { content, state, offers: () => offers(content, state, 'pub-regular-fox') };
    const turn = await writtenChats(session, online, () => true, async () => shipped as WrittenChats).turn('pub-regular-fox', null, []);
    expect(turn!.options.filter((o) => o.gossip).length).toBeGreaterThanOrEqual(2);
    const replies = turn!.options.map((o) => [o.text, () => undefined, o.leave ? 'Leave' : undefined, o.aside ? 'aside' : o.gossip ? 'gossip' : undefined] as const);
    const shown = suggested(replies, []).map(([text]) => text);
    expect(shown).toHaveLength(MAX_SUGGESTIONS);
    const coopAsk = (shipped.chats['pub-regular-fox'] as { id: string; topics: { ask: string }[] }[]).find(
      (stage) => stage.id === 'act1-before-graffiti',
    )!.topics[0]!.ask;
    expect(shown).toContain(coopAsk);
  });
});
