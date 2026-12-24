// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Content, type GameState, newGame, SONG_NOTE_MAX_CHARS, SONG_NOTES, songPicks } from '../../../src/domain';
import { apply, type Command, type GameEvent } from '../../../src/rules';

// Rules tests for openspec/specs/worlds/spec.md, "A song from the dream": what the player came
// across turns up in the dream, they pick some of it, and a song is composed from the picks.

const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const tick = (dtMs = 100): Command => ({ type: 'tick', dtMs });

type Step = { state: GameState; events: GameEvent[] };

/** Applies each command, then ticks while the player walks or a cutscene waits. */
function play(content: Content, state: GameState, commands: readonly Command[]): Step {
  let played: Step = { state, events: [] };
  const step = (command: Command) => {
    const next = apply(content, played.state, command);
    played = { state: next.state, events: [...played.events, ...next.events] };
  };
  for (const command of commands) {
    step(command);
    while (played.state.walk || played.state.cue) step(tick());
  }
  return played;
}

describe('the dream', () => {
  it("fits every note of the game's own characters, every trigger fired", () => {
    const content = loadContent();
    for (const [id, character] of Object.entries(content.characters)) {
      const fired = (character.triggers ?? []).map((t) => `${id}/${t.id}`);
      const [pick] = songPicks(content, { met: { [id]: { how: 'talked', room: 'pub' } }, fired, inventory: { carried: [], pickedUp: [] } }, [id]);
      expect(pick!.notes.length).toBeLessThanOrEqual(SONG_NOTES);
      for (const note of pick!.notes) expect(note.length, `${id}: ${note}`).toBeLessThanOrEqual(SONG_NOTE_MAX_CHARS);
    }
  });
});

describe('sing', () => {
  // Requirement: singing along (schema 1.92): the stadium's crowd sings with the cat, and sings the
  // chorus back while the camera pulls back over the whole stadium.
  it('has the stadium crowd sing along, and sing the last verse back as the camera pulls back', () => {
    const content = loadContent();
    const song = { picks: ['busker'], lines: ['a', 'b', 'c', 'd'] };
    const start = { ...newGame(content), act: '4-band', room: 'stadium', song };
    const events = play(content, start, [activate('stage')]).events;
    const said = events.flatMap((e) => (e.type === 'said' ? [[e.line, e.by]] : []));
    expect(said.filter(([, by]) => by !== 'baa-no' && by !== 'bartender')).toEqual([
      ['"a / b"', 'player'],
      ['"c / d"', 'player'],
      ['"c / d"', 'crowd'],
      ['"c / d"', 'crowd'],
    ]);
    const crowd = events.flatMap((e) => (e.type === 'performed' && e.who === 'crowd' ? [e.perform] : []));
    expect(crowd[0]).toBe('sing');
    expect(crowd.at(-1)).toBeNull();
    // The crowd sings from the first verse until after the cheer, through the pull back.
    const order = events.map((e) => (e.type === 'performed' && e.who === 'crowd' ? `crowd:${e.perform}` : e.type));
    expect(order.indexOf('crowd:sing')).toBeLessThan(order.indexOf('said', order.indexOf('crowd:sing')));
    expect(order.indexOf('pulledBack')).toBeLessThan(order.lastIndexOf('crowd:null'));
  });
});
