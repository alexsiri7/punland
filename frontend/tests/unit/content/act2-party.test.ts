// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';

// The party after the first show (Alex 2026-12-21): once Hare Styles has had a word, it carries on
// upstairs, everyone dancing, the three crows too, to "Murder on the Dance Floor"; then closing up.
const content = loadContent();
const party = content.rooms['pub-party']!;

describe('the party upstairs', () => {
  it('is announced after Hare Styles, and everyone goes up to it', () => {
    const effects = content.acts.find((a) => a.id === '2')!.onStart!;
    const hare = effects.map((e) => 'say' in e && e.by === 'hare-styles').lastIndexOf(true);
    const announced = effects.findIndex((e) => 'say' in e && e.by === 'baa-no' && /party carries on upstairs/.test(e.say));
    expect(hare).toBeGreaterThan(-1);
    expect(announced).toBeGreaterThan(hare);
    expect(effects.at(-1)).toEqual({ goTo: 'pub-party' });
  });

  it('has everyone dancing, all three crows among them, to its own song', () => {
    expect(party.music).toBe('music/murder-on-the-dance-floor');
    const dancing = party.hotspots.flatMap((h) => ('entity' in h.target && ['dance', 'disco', 'twist'].includes(h.target.pose ?? '') ? [h.target.entity] : []));
    expect(dancing).toHaveLength(party.hotspots.length);
    expect(dancing).toEqual(expect.arrayContaining(['sheryl-caw', 'second-crow', 'third-crow', 'hare-styles', 'bartender']));
  });
});
