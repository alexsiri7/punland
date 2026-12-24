import { describe, expect, it } from 'vitest';
import { postSubject } from '../../../src/domain';
import { loadContent } from '../../../src/content';
import { POST_WORLD } from '../../../src/presentation/ui/post';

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
      Object.values(content.characters).some((c) =>
        [c.name, c.stranger].some((name) => name && line.toLowerCase().includes(name.toLowerCase())),
      ),
    );
    // A look about someone never shows just the scene.
    if (aboutSomeone) expect(subject).not.toHaveProperty('node');
  });

  it("the bartender's message in the pigeonhole shows the bartender", () => {
    const message = looks.find((l) => l.hotspot.id === 'pigeonholes' && l.interaction.effects.some((e) => 'say' in e && /bartender/i.test(e.say)));
    expect(message && postSubject(content, message.hotspot, message.interaction)).toEqual({ characters: ['bartender'] });
  });

  it('a look about the red stain shows the Song Master, not the stories rack', () => {
    const stain = looks.find((l) => l.hotspot.id === 'stories' && l.interaction.effects.some((e) => 'say' in e && /^The stories keep spinning round to that red stain/.test(e.say)));
    expect(stain && postSubject(content, stain.hotspot, stain.interaction)).toEqual({ characters: ['song-master'] });
  });

  it('the lawyer ad shows the lawyer', () => {
    const ad = looks.find((l) => l.hotspot.id === 'suggested' && l.interaction.effects.some((e) => 'caption' in e && /ATTURNIP/.test(e.caption)));
    expect(ad && postSubject(content, ad.hotspot, ad.interaction)).toEqual({ characters: ['atturnip'] });
  });

  it("the band's group chat shows the members who wrote in it, not Bark, who the player names after", () => {
    const chat = looks.find((l) => l.hotspot.id === 'unread' && l.interaction.effects.some((e) => 'caption' in e));
    expect(chat && postSubject(content, chat.hotspot, chat.interaction)).toEqual({ bandChat: true });
  });

  it('the detectives ad shows Starchy and Husk', () => {
    const ad = looks.find((l) => l.hotspot.id === 'suggested' && l.interaction.effects.some((e) => ('say' in e && /STARCHY/.test(e.say)) || ('caption' in e && /STARCHY/.test(e.caption))));
    expect(ad && postSubject(content, ad.hotspot, ad.interaction)).toEqual({ characters: ['starchy', 'husk'] });
  });
});

// worlds spec, "A message is in its post": a message the player reads online (a post, a comment, an
// ad, a headline) is written in the post's picture, a `caption` or a line by whoever posted it, never
// quoted in the player's own line, which would put it in his mouth instead of the picture.
describe('online messages', () => {
  const quoting = /(^|[\s:])['"“‘]|[.!?,]['"”’]/u;
  const allLooks = Object.entries(content.rooms)
    .filter(([, room]) => room.world === POST_WORLD)
    .flatMap(([roomId, room]) =>
      room.hotspots.flatMap((hotspot) =>
        hotspot.interactions
          .filter((interaction) => interaction.verb === 'look')
          .flatMap((interaction) =>
            interaction.effects.flatMap((e) => ('say' in e && e.by === undefined ? [[`${roomId} ${hotspot.id}`, e.say] as const] : [])),
          ),
      ),
    );

  it.each(allLooks)('%s: the player quotes no message', (_, line) => {
    expect(line).not.toMatch(quoting);
  });
});
