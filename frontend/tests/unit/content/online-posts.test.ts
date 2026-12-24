import { describe, expect, it } from 'vitest';
import { postSubject } from '../../../src/domain';
import { loadContent } from '../../../src/content';
import { POST_WORLD } from '../../../src/presentation/ui/post';
import { having, hotspotIn } from './files';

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
    const message = hotspotIn(content, 'inbox', 'pigeonholes');
    expect(postSubject(content, message, having(message.interactions, { act: '3' }))).toEqual({ characters: ['bartender'] });
  });

  it('a look about the red stain shows the Song Master, not the stories rack', () => {
    const stories = hotspotIn(content, 'timeline', 'stories');
    expect(postSubject(content, stories, having(stories.interactions, { not: { flag: 'news-read' } }))).toEqual({ characters: ['song-master'] });
  });

  it('the lawyer ad shows the lawyer', () => {
    // The ad Act 3 shows whenever it has nothing else to.
    const suggested = hotspotIn(content, 'timeline', 'suggested');
    const ad = suggested.interactions.find((i) => i.when?.length === 1 && 'act' in i.when[0]! && i.when[0].act === '3')!;
    expect(postSubject(content, suggested, ad)).toEqual({ characters: ['atturnip'] });
  });

  it("the band's group chat shows the members who wrote in it, not Bark, who the player names after", () => {
    const chat = looks.find((l) => l.hotspot.id === 'unread' && l.interaction.effects.some((e) => 'caption' in e));
    expect(chat && postSubject(content, chat.hotspot, chat.interaction)).toEqual({ bandChat: true });
  });

  it('the detectives ad shows Starchy and Husk', () => {
    const suggested = hotspotIn(content, 'timeline', 'suggested');
    expect(postSubject(content, suggested, having(suggested.interactions, { set: 'detectives-ad' }))).toEqual({ characters: ['starchy', 'husk'] });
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
