import { describe, expect, it } from 'vitest';
import { postSubject } from '../../src/domain';
import { loadContent } from '../../src/content';
import { POST_WORLD } from '../../src/presentation/ui/post';

// worlds spec, "A post's photo": every post in the online world, in every act, has a subject (who
// or what it is about), and a post whose lines are about someone, or the band, shows them, never
// the room the look is in.

const content = loadContent();
const looks = Object.entries(content.rooms)
  .filter(([, room]) => room.world === POST_WORLD)
  .flatMap(([roomId, room]) =>
    room.hotspots.flatMap((hotspot) =>
      hotspot.interactions
        .map((interaction, i) => ({ roomId, hotspot, interaction, i }))
        .filter(({ interaction }) => interaction.verb === 'look' && interaction.item === undefined)
        .filter(({ interaction }) => interaction.effects.some((e) => 'say' in e && e.by === undefined)),
    ),
  );

describe('online posts', () => {
  it('there are some to check', () => {
    expect(looks.length).toBeGreaterThan(20);
  });

  it.each(looks.map((l) => [`${l.roomId} ${l.hotspot.id} #${l.i}`, l] as const))('%s has a subject', (_, look) => {
    const subject = postSubject(content, look.hotspot, look.interaction);
    expect(subject).not.toBeNull();
    const lines = look.interaction.effects.flatMap((e) => ('say' in e && e.by === undefined ? [e.say] : []));
    const aboutSomeone = lines.some((line) =>
      Object.values(content.characters).some((c) => c.name && line.toLowerCase().includes(c.name.toLowerCase())),
    );
    // A look about someone never shows just the scene.
    if (aboutSomeone) expect(subject).not.toHaveProperty('node');
  });

  it('the detectives ad shows Starchy and Husk', () => {
    const ad = looks.find((l) => l.hotspot.id === 'suggested' && l.interaction.effects.some((e) => ('say' in e && /STARCHY/.test(e.say)) || ('caption' in e && /STARCHY/.test(e.caption))));
    expect(ad && postSubject(content, ad.hotspot, ad.interaction)).toEqual({ characters: ['starchy', 'husk'] });
  });
});
