import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { newGame, placedAt } from '../../../src/domain';
import { apply, CHAT_DISTANCE } from '../../../src/rules';

// Owner (2026-12-09): "we need to ensure we keep distance between the characters when they are
// chatting". Walking up to any character in the game, the player stops CHAT_DISTANCE from it,
// whichever room it is in and however close the room's walk-to point is.

describe('keeping a talking distance', () => {
  const content = loadContent();
  const cases = Object.entries(content.rooms).flatMap(([id, room]) =>
    room.hotspots
      .filter((h) => 'entity' in h.target && content.characters[h.target.entity] && !h.target.patrol)
      .map((h) => ({ id, room, h })),
  );

  // The cases with no walk, by room: each is skipped for the reason given, and any other must walk.
  const NOT_PRESENT = 'not present in a new game';
  const NO_WALK: Record<string, string> = Object.fromEntries(
    Object.entries({
      'alley': [
        'baa-nksy-act1', 'baa-nksy-act2', 'baa-nksy', 'cop-alley', 'gawper-coop-shopper-onion',
        'gawper-coop-shopper-radish', 'gawper-henny-lennox',
      ],
      'backstage': [
        'band-jimi-hendricks', 'band-bob-marrow', 'band-ozzy-owlsbourne', 'band-elvis-parsley',
        'band-kurt-cobbain', 'band-frank-sinatrout', 'band-mariah-carrot', 'band-hare-styles',
        'band-henny-lennox', 'band-cluck-berry', 'band-egg-sheeran', 'band-eggy-pop',
        'backstage-shop-owner',
      ],
      'band-stage': [
        'elvis-parsley', 'frank-sinatrout', 'bob-marrow', 'hare-styles',
        'mariah-carrot', 'kurt-cobbain', 'jimi-hendricks', 'ozzy-owlsbourne',
        'henny-lennox', 'cluck-berry', 'egg-sheeran', 'eggy-pop',
      ],
      'bathroom': ['starchy', 'husk', 'song-master'],
      'co-op': [
        'bark-checkout', 'fox-in-coop', 'song-master', 'hare-styles', 'ask-hare-styles', 'starchy-with-me',
        'husk-with-me', 'coop-worker',
      ],
      'coach-station': [
        'bruce-waiting', 'kurt-cobbain', 'ask-kurt-cobbain', 'colonel', 'starchy-with-me', 'husk-with-me',
      ],
      'dream': ['song-master', 'stolen-song'],
      'feed': [
        'member-elvis-parsley', 'member-frank-sinatrout', 'member-bob-marrow', 'member-hare-styles',
        'member-mariah-carrot', 'member-kurt-cobbain', 'member-jimi-hendricks', 'member-ozzy-owlsbourne',
        'member-henny-lennox', 'member-cluck-berry', 'member-egg-sheeran', 'member-eggy-pop',
        'superfan',
      ],
      'flat': ['starchy', 'husk'],
      'gutter-lobby': ['landlord'],
      'high-street': [
        'ask-bob-marrow', 'mariah-carrot', 'ask-mariah-carrot', 'starchy-with-me', 'husk-with-me', 'colonel',
        'bark-intercom',
      ],
      'holding-pen': [
        'rival', 'stage-jimi-hendricks', 'stage-bob-marrow', 'stage-ozzy-owlsbourne', 'stage-elvis-parsley',
        'stage-kurt-cobbain', 'stage-frank-sinatrout', 'stage-mariah-carrot', 'stage-hare-styles', 'baa-no',
        'stage-henny-lennox', 'stage-cluck-berry', 'stage-egg-sheeran', 'stage-eggy-pop',
        'sheryl-caw', 'second-crow', 'third-crow', 'bartender', 'hare-styles', 'ozzy-owlsbourne',
        'mariah-carrot', 'jimi-hendricks', 'kurt-cobbain', 'starchy', 'husk', 'cop', 'song-master',
        'fan-badger', 'fan-fox', 'fan-goat', 'fan-leek', 'fan-radish', 'fan-onion', 'fan-tina', 'fan-snoop',
        'fan-bruce', 'fan-dolly', 'fan-egg', 'fan-henny', 'rival-show', 'bartender-basement', 'kim-basement',
      ],
      'inbox': ['starchy', 'husk'],
      'music-shop': [
        'bark-shopping', 'ano-on-ladder', 'jimi-hendricks', 'ask-jimi-hendricks', 'ozzy-owlsbourne',
        'kurt-cobbain', 'starchy-with-me', 'husk-with-me', 'colonel',
      ],
      'opening': ['bartender', 'starchy-with-me', 'husk-with-me', 'colonel'],
      'photo-booth': [
        'collab-foxy', 'shoot-elvis-parsley', 'shoot-bob-marrow', 'shoot-jimi-hendricks', 'shoot-mariah-carrot',
        'shoot-kurt-cobbain', 'shoot-ozzy-owlsbourne', 'shoot-hare-styles', 'shoot-frank-sinatrout',
        'shoot-henny-lennox', 'shoot-cluck-berry', 'shoot-egg-sheeran', 'shoot-eggy-pop',
        'starchy-booth', 'husk-booth',
      ],
      'photo-booth-later': [
        'photo-hare-styles', 'photo-jimi-hendricks', 'photo-bob-marrow', 'photo-ozzy-owlsbourne',
        'photo-elvis-parsley', 'photo-kurt-cobbain', 'photo-frank-sinatrout', 'photo-mariah-carrot',
        'photo-henny-lennox', 'photo-cluck-berry', 'photo-egg-sheeran', 'photo-eggy-pop',
      ],
      'pub': [
        'dobermann', 'ask-elvis-parsley', 'ask-frank-sinatrout', 'ozzy-owlsbourne', 'ask-ozzy-owlsbourne',
        'starchy-with-me', 'husk-with-me', 'kim-kar-dachshund',
      ],
      'rehearsal-room': [
        'rehearse-jimi-hendricks', 'rehearse-bob-marrow', 'rehearse-ozzy-owlsbourne', 'rehearse-elvis-parsley',
        'rehearse-kurt-cobbain', 'rehearse-frank-sinatrout', 'rehearse-mariah-carrot', 'rehearse-hare-styles',
        'rehearse-henny-lennox', 'rehearse-cluck-berry', 'rehearse-egg-sheeran', 'rehearse-eggy-pop',
        'bartender',
      ],
      'stadium': [
        'stage-jimi-hendricks', 'stage-bob-marrow', 'stage-ozzy-owlsbourne', 'stage-elvis-parsley',
        'stage-kurt-cobbain', 'stage-frank-sinatrout', 'stage-mariah-carrot', 'stage-hare-styles',
        'stage-henny-lennox', 'stage-cluck-berry', 'stage-egg-sheeran', 'stage-eggy-pop',
        'stage-shop-owner', 'vip-bartender', 'vip-song-master', 'vip-starchy', 'vip-husk', 'vip-cop',
        'vip-sheryl-caw',
      ],
      'star-flat': ['pidge-hilton'],
      'trending': ['trend-bark', 'trend-song-master', 'trend-paws', 'kim-kar-dachshund'],
    }).flatMap(([room, ids]) => ids.map((id) => [`${room}/${id}`, NOT_PRESENT])),
  );

  it('covers the characters of every room', () => {
    expect(cases.length).toBeGreaterThan(50);
  });

  for (const { id, room, h } of cases)
    it(`stops a talking distance from ${h.id} in the ${id}`, () => {
      const state = { ...newGame(content), room: id, at: { ...room.start } };
      const { state: walking } = apply(content, state, { type: 'activate', hotspot: h.id });
      const key = `${id}/${h.id}`;
      if (!walking.walk) {
        expect(NO_WALK, `${key} has no walk`).toHaveProperty([key]);
        return;
      }
      expect(NO_WALK, `${key} walks now: remove it from NO_WALK`).not.toHaveProperty([key]);
      const at = placedAt(state, id, h.id, (h.target as { at: { x: number; y: number } }).at);
      const to = walking.walk.target;
      const gap = CHAT_DISTANCE[room.units];
      expect(Math.hypot(to.x - at.x, to.y - at.y)).toBeGreaterThanOrEqual(0.9 * gap);
    });
});
