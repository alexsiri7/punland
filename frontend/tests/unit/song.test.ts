// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import {
  candidatePoses,
  type Content,
  fallbackSong,
  fromSave,
  type GameState,
  isSaveGame,
  memoryHotspot,
  newGame,
  SONG_NOTE_MAX_CHARS,
  SONG_NOTES,
  type SongPick,
  songPicks,
  speechMs,
  toSave,
  verses,
} from '../../src/domain';
import { sceneView } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { apply, type Command, type GameEvent, isPresent } from '../../src/rules';
import { edited, files } from './fixtures/content';

// Rules tests for openspec/specs/worlds/spec.md, "A song from the dream": what the player came
// across turns up in the dream, they pick some of it, and a song is composed from the picks.

const spots = [
  { x: 300, y: 540 },
  { x: 500, y: 540 },
  { x: 700, y: 540 },
];

/** The fixture with a dream that writes a song once there is open-mic material: 2 picks, the busker and bartender as essentials. */
function songContent(compose: Record<string, unknown> = {}): Content {
  return edited({
    'rooms/dream': (room) => {
      room.onStart = [
        {
          when: [{ gathered: 'open-mic' }, { not: { flag: 'wrote' } }],
          effects: [
            { say: 'Everyone is here.' },
            { compose: 2, essentials: ['busker', 'bartender'], spots, ...compose },
            { say: 'A song!' },
            { sing: 'La la la.' },
            { give: 'string' },
            { set: 'wrote', to: true },
          ],
        },
      ];
    },
  });
}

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

/** In the street with the flyer picked up, the bartender talked to and the busker seen, then into the dream. */
function intoTheDream(content: Content): Step {
  const street = play(content, newGame(content), [activate('flyer'), activate('door'), activate('bartender')]);
  const left = play(content, street.state, [{ type: 'leave' }]);
  return play(content, left.state, [{ type: 'enterWorld', world: 'dream' }]);
}

describe('coming across things', () => {
  it('counts the start items as held, what is in a room as seen, a conversation as talked, a pick-up as held', () => {
    const content = songContent();
    expect(newGame(content).met).toEqual({ guitar: { how: 'held', room: 'street' } });
    const { state } = play(content, newGame(content), [activate('flyer'), activate('door'), activate('bartender')]);
    expect(state.met).toEqual({
      guitar: { how: 'held', room: 'street' },
      flyer: { how: 'held', room: 'street' },
      bartender: { how: 'talked', room: 'pub' },
      busker: { how: 'seen', room: 'pub' },
    });
  });

  it('counts a character heard in a cutscene as talked', () => {
    const content = songContent();
    const pub = play(content, newGame(content), [activate('door')]);
    expect(pub.state.met.busker).toEqual({ how: 'seen', room: 'pub' });
    const { state } = play(content, pub.state, [activate('busker')]);
    expect(state.met.busker).toEqual({ how: 'talked', room: 'pub' });
  });
});

describe('the dream', () => {
  it('has a hidden hotspot for each character and object some room places, and the essentials', () => {
    const content = songContent();
    const memories = content.rooms.dream!.hotspots.filter((h) => h.memory !== undefined);
    expect(memories.map((h) => h.id)).toEqual(['memory:bartender', 'memory:busker', 'memory:flyer']);
    expect(memories.every((h) => !isPresent(content, newGame(content), h))).toBe(true);
    // The rooms without a compose get none.
    expect(content.rooms.pub!.hotspots.some((h) => h.memory !== undefined)).toBe(false);
  });

  it('shows what the player came across, talked to before seen, and not what stands there already', () => {
    const content = songContent();
    const { state, events } = intoTheDream(content);
    // The flyer stands in the dream by its own hotspot, so it is not drawn twice.
    expect(state.composing).toMatchObject({ need: 2, candidates: ['bartender', 'busker'], picks: [] });
    expect(events).toContainEqual({ type: 'hotspotShown', hotspot: 'memory:bartender' });
    expect(events).toContainEqual({ type: 'entityMoved', hotspot: 'memory:busker', from: spots[1], to: spots[1], ms: 0 });
    expect(state.placed['dream/memory:bartender']).toEqual(spots[0]);
    // The rest of the cutscene waits for the song.
    expect(state.cue).toBeNull();
    expect(state.inventory.carried).not.toContain('string');
  });

  it('keeps at most one candidate per spot', () => {
    const content = songContent({ compose: 1, spots: [spots[0]] });
    const { state } = intoTheDream(content);
    expect(state.composing?.candidates).toEqual(['bartender']);
  });

  it('fills up with the essentials on a run that came across too little', () => {
    const content = songContent();
    const dreaming = { ...newGame(content), journey: { left: {}, gathered: ['open-mic'] } };
    const { state } = play(content, dreaming, [{ type: 'enterWorld', world: 'dream' }]);
    expect(state.composing?.candidates).toEqual(['busker', 'bartender']);
  });

  it('takes only picks while the song is written, and a pick again drops it', () => {
    const content = songContent();
    const { state } = intoTheDream(content);
    for (const command of [{ type: 'walk', to: { x: 200, y: 550 } }, activate('flyer'), { type: 'enterWorld', world: 'street' }] as Command[]) {
      expect(apply(content, state, command).state).toBe(state);
    }
    const once = apply(content, state, activate('memory:busker'));
    expect(once.events).toEqual([{ type: 'songPicked', hotspot: 'memory:busker', entity: 'busker', picked: true }]);
    expect(once.state.composing?.picks).toEqual(['busker']);
    expect(once.state.walk).toBeNull();
    const dropped = apply(content, once.state, activate('memory:busker'));
    expect(dropped.state.composing?.picks).toEqual([]);
  });

  it('asks for the song once the picks are in, with what happened with each', () => {
    const content = songContent();
    const { state } = intoTheDream(content);
    const { state: asked, events } = play(content, state, [activate('memory:busker'), activate('memory:bartender')]);
    expect(asked.composing).toMatchObject({ picks: ['busker', 'bartender'], asked: true });
    expect(events.find((e) => e.type === 'songRequested')).toEqual({
      type: 'songRequested',
      picks: [
        { id: 'busker', name: 'Busker', kind: 'character', notes: ['the cat saw them at it'] },
        { id: 'bartender', name: 'Bartender', kind: 'character', notes: ['talked with the cat at it'] },
      ],
    });
    // Waiting for the song, nothing else is taken, not even a pick.
    expect(apply(content, asked, activate('memory:busker')).state).toBe(asked);
  });

  it("cuts each note to what the backend takes, so a long trigger's condition never costs the AI's song", () => {
    // POST /song/compose refuses (422) a note over 160 characters or more than 6 notes, and the
    // game then sings its own song: in a real playthrough most picks had one.
    const condition = `the cat has done ${'a great many things, '.repeat(12)}and you saw it`;
    const content = edited({
      characters: (file) => {
        const bartender = file.characters.find((c: { id: string }) => c.id === 'bartender');
        bartender.triggers = Array.from({ length: 8 }, (_, i) => ({ id: `t${i}`, condition, line: 'Right.', onFire: [] }));
      },
    });
    const [pick] = songPicks(
      content,
      { met: { bartender: { how: 'talked', room: 'pub' } }, fired: Array.from({ length: 8 }, (_, i) => `bartender/t${i}`), inventory: { carried: [], pickedUp: [] } },
      ['bartender'],
    );
    expect(pick!.notes).toHaveLength(SONG_NOTES);
    for (const note of pick!.notes) expect(note.length).toBeLessThanOrEqual(SONG_NOTE_MAX_CHARS);
    expect(pick!.notes[1]).toMatch(/^it happened: the cat has done a great many things, .*[a-z]…$/);
  });

  it("fits every note of the game's own characters, every trigger fired", () => {
    const content = loadContent();
    for (const [id, character] of Object.entries(content.characters)) {
      const fired = (character.triggers ?? []).map((t) => `${id}/${t.id}`);
      const [pick] = songPicks(content, { met: { [id]: { how: 'talked', room: 'pub' } }, fired, inventory: { carried: [], pickedUp: [] } }, [id]);
      expect(pick!.notes.length).toBeLessThanOrEqual(SONG_NOTES);
      for (const note of pick!.notes) expect(note.length, `${id}: ${note}`).toBeLessThanOrEqual(SONG_NOTE_MAX_CHARS);
    }
  });

  it('sings the composed song, keeps it, and goes on with the cutscene', () => {
    const content = songContent();
    const { state } = intoTheDream(content);
    const asked = play(content, state, [activate('memory:busker'), activate('memory:bartender')]).state;
    const lines = ['One', 'two', 'three'];
    const { state: sung, events } = play(content, asked, [{ type: 'songComposed', lines }]);
    expect(sung.song).toEqual({ picks: ['busker', 'bartender'], lines });
    expect(sung.composing).toBeUndefined();
    expect(events).toContainEqual({ type: 'songComposed', lines });
    expect(events).toContainEqual({ type: 'hotspotHidden', hotspot: 'memory:busker' });
    const said = events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(said).toEqual(['A song!', '"One / two"', '"three"']);
    expect(sung.inventory.carried).toContain('string');
    expect(sung.flags.wrote).toBe(true);
  });

  it('composes the song itself without the AI, the same picks giving the same song', () => {
    const content = songContent();
    const asked = play(content, intoTheDream(content).state, [activate('memory:busker'), activate('memory:bartender')]).state;
    const a = apply(content, asked, { type: 'songComposed', lines: null }).state.song;
    const b = apply(content, asked, { type: 'songComposed', lines: [] }).state.song;
    expect(a?.lines.length).toBe(4);
    expect(a?.lines.join(' ')).toContain('Busker');
    expect(a?.lines.join(' ')).toContain('Bartender');
    expect(b).toEqual(a);
  });

  it('ignores a song nobody asked for', () => {
    const content = songContent();
    const state = newGame(content);
    expect(apply(content, state, { type: 'songComposed', lines: ['Hm.'] }).state).toBe(state);
  });
});

describe('sing', () => {
  const stage = (song: GameState['song']) => {
    const content = edited({
      'rooms/pub': (room) => {
        room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({
          verb: 'look',
          effects: [{ say: 'My song.' }, { sing: 'An old one.' }, { say: 'Thanks!' }],
        });
      },
    });
    return play(content, { ...newGame(content), room: 'pub', song }, [activate('bar')]).events;
  };

  it('sings the song, two lines at a time, each held up while it is said', () => {
    const events = stage({ picks: ['busker'], lines: ['a', 'b', 'c', 'd'] });
    expect(events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).toEqual(['My song.', '"a / b"', '"c / d"', 'Thanks!']);
  });

  it('says its own line in a game with no song composed', () => {
    const events = stage(null);
    expect(events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).toEqual(['My song.', 'An old one.', 'Thanks!']);
  });

  it('pairs lines into verses', () => {
    expect(verses(['a', 'b', 'c'])).toEqual(['"a / b"', '"c"']);
    expect(speechMs(verses(['a', 'b'])[0]!)).toBeGreaterThan(0);
  });
});

describe('the fallback song', () => {
  const picks: SongPick[] = [
    { id: 'rival', name: 'Bark Anthony', kind: 'character', notes: ['talked with the cat at The Three Crows'] },
    { id: 'guitar', name: 'Guitar', kind: 'object', notes: ['the cat held it'] },
    { id: 'coach', name: 'Coach', kind: 'object', notes: ['the cat came across it at The coach station'] },
    { id: 'song-master', name: 'Song Master', kind: 'character', notes: [] },
  ];

  it('gives two lines a pick, naming each, the same every time', () => {
    const song = fallbackSong(picks);
    expect(song).toHaveLength(8);
    expect(song).toEqual(fallbackSong(structuredClone(picks)));
    expect(song[0]).toContain('Bark Anthony down at The Three Crows');
    expect(song.join(' ')).toContain('guitar');
    expect(song.join(' ')).toContain('coach');
    expect(song.join(' ')).toContain('Song Master');
  });

  it('says "the" mid-line, but keeps the The of a name in capitals', () => {
    const song = fallbackSong([
      { id: 'rival', name: 'Bark Anthony', kind: 'character', notes: ['talked with the cat at The music shop'] },
      { id: 'mayor', name: 'The Mayor', kind: 'character', notes: [] },
      { id: 'cop', name: 'Cop', kind: 'character', notes: ['talked with the cat at The Three Crows'] },
    ]);
    expect(song[0]).toBe('Bark Anthony down at the music shop,');
    expect(song[2]).toBe('I still hear the Mayor,');
    expect(song.join(' ')).not.toContain('at the Three Crows');
  });
});

describe('saving', () => {
  it('saves what was come across and the song, and resumes them', () => {
    const content = songContent();
    const state = {
      ...newGame(content),
      met: { busker: { how: 'talked' as const, room: 'pub' } },
      song: { picks: ['busker'], lines: ['a', 'b'] },
    };
    const save = toSave(state, content);
    expect(save).toMatchObject({ met: state.met, song: state.song });
    expect(isSaveGame({ ...save, savedAt: 'now' })).toBe(true);
    expect(isSaveGame({ ...save, savedAt: 'now', met: { busker: { how: 'hugged', room: 'pub' } } })).toBe(false);
    expect(isSaveGame({ ...save, savedAt: 'now', song: { picks: 'busker' } })).toBe(false);
    expect(fromSave(save, content)).toMatchObject({ met: state.met, song: state.song });
    expect(toSave(newGame(content), content)).not.toHaveProperty('song');
  });

  it('never saves a song being written', () => {
    const content = songContent();
    const { state } = intoTheDream(content);
    expect(toSave(state, content)).not.toHaveProperty('composing');
  });
});

describe('the content', () => {
  const dream = (effects: unknown[], where: 'onStart' | 'onFire' = 'onStart') =>
    validateContent({
      ...files,
      ...(where === 'onStart'
        ? { 'content/rooms/dream.json': { ...files['content/rooms/dream.json'], onStart: [{ effects }] } }
        : {
            'content/characters.json': {
              ...files['content/characters.json'],
              characters: [
                {
                  id: 'busker',
                  name: 'Busker',
                  model: 'character/busker',
                  triggers: [{ id: 'song', condition: 'asked', onFire: [{ effects }] }],
                },
                files['content/characters.json'].characters[0],
              ],
            },
          }),
    });

  it('takes a compose with enough essentials and spots, and a sing', () => {
    expect(dream([{ compose: 2, essentials: ['busker', 'flyer'], spots: spots.slice(0, 2) }, { sing: 'La.' }])).toEqual([]);
  });

  it('refuses a compose with too few essentials or spots, or unknown ones, or one in a character', () => {
    const at = 'content/rooms/dream.json';
    expect(dream([{ compose: 2, essentials: ['busker'], spots }])).toContainEqual(
      expect.objectContaining({ file: at, field: 'onStart[0].effects[0].essentials' }),
    );
    expect(dream([{ compose: 3, essentials: ['busker', 'flyer', 'bartender'], spots: spots.slice(0, 2) }])).toContainEqual(
      expect.objectContaining({ file: at, field: 'onStart[0].effects[0].spots' }),
    );
    expect(dream([{ compose: 1, essentials: ['nobody'], spots }])).toContainEqual(
      expect.objectContaining({ file: at, field: 'onStart[0].effects[0].essentials[0]' }),
    );
    expect(dream([{ compose: 1.5, essentials: ['busker', 'flyer'], spots }])).toContainEqual(
      expect.objectContaining({ file: at, field: 'onStart[0].effects[0].compose' }),
    );
    expect(dream([{ compose: 1, essentials: ['busker'], spots }], 'onFire')).toContainEqual(
      expect.objectContaining({ file: 'content/characters.json' }),
    );
  });

  it('names a candidate hotspot after its character or object', () => {
    const content = songContent();
    const hotspot = content.rooms.dream!.hotspots.find((h) => h.id === memoryHotspot('busker'));
    expect(hotspot).toMatchObject({ name: 'Busker', target: { entity: 'busker' }, memory: 'busker' });
  });

  it('accepts optional pose on compose spots and rejects unknown poses', () => {
    expect(
      dream([
        {
          compose: 2,
          essentials: ['busker', 'flyer'],
          spots: [
            { x: 300, y: 540, pose: 'sit' },
            { x: 500, y: 540 },
          ],
        },
      ]),
    ).toEqual([]);
    expect(
      dream([
        {
          compose: 2,
          essentials: ['busker', 'flyer'],
          spots: [
            { x: 300, y: 540, pose: 'dance' },
            { x: 500, y: 540 },
          ],
        },
      ]),
    ).toContainEqual(expect.objectContaining({ file: 'content/rooms/dream.json', field: 'onStart[0].effects[0].spots[0].pose' }));
  });

  it('gives seated compose spots a sit pose for characters only, never for objects', () => {
    const posedSpots = [
      { x: 300, y: 540, pose: 'sit' },
      { x: 500, y: 540, pose: 'sit' },
      { x: 700, y: 540 },
    ];
    const content = songContent({ essentials: ['busker', 'flyer'], spots: posedSpots });
    const composeEffect = content.rooms.dream!.onStart![0]!.effects[1]!;
    if (!('compose' in composeEffect)) throw new Error('expected compose effect');
    expect(candidatePoses(content, composeEffect, ['busker', 'flyer', 'bartender'])).toEqual({ busker: 'sit' });

    const { state } = intoTheDream(content);
    // bartender (spot 0, sit) and busker (spot 1, sit) are characters -> both sit.
    expect(state.composing?.poses).toEqual({ bartender: 'sit', busker: 'sit' });
    // Even if an object lands on a seated spot, sceneView leaves its pose undefined.
    const session = new GameSession(
      content,
      {
        ...state,
        composing: { ...state.composing!, candidates: ['bartender', 'flyer'], poses: { bartender: 'sit' } },
      },
      { save: async () => {} },
    );
    const view = sceneView(session);
    const bartender = view.entities.find((e) => e.hotspot === memoryHotspot('bartender'));
    const flyer = view.entities.find((e) => e.hotspot === memoryHotspot('flyer'));
    expect(bartender).toMatchObject({ pose: 'sit' });
    expect(flyer).not.toHaveProperty('pose');
  });
});
