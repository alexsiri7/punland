// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import { validateAssets } from '../../src/assets/validate';
import {
  candidatePoses,
  type Content,
  DEFAULT_NEED_MORE,
  fallbackMemorySong,
  fallbackSong,
  fromSave,
  type GameState,
  isSaveGame,
  memoryCandidates,
  memoryHotspot,
  memoryTagScore,
  newGame,
  sameMemories,
  SONG_NOTE_MAX_CHARS,
  SONG_NOTES,
  SONG_QUALITY_FACTOR,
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
import registryFile from '../../src/assets/models.json';
import { modelFiles } from './support/files';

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

  describe('the order of the candidates', () => {
    const content = songContent();
    const dreaming = (met: GameState['met']) => {
      const state = { ...newGame(content), met, journey: { left: {}, gathered: ['open-mic'] } };
      return play(content, state, [{ type: 'enterWorld', world: 'dream' }]).state.composing?.candidates;
    };
    const seen = { how: 'seen', room: 'pub' } as const;
    const held = { how: 'held', room: 'pub' } as const;
    const talked = { how: 'talked', room: 'pub' } as const;

    it('is the content order for those met the same way, whatever order they were met in', () => {
      // The backend keeps a save as jsonb, which does not keep the order of an object's keys.
      expect(dreaming({ busker: talked, bartender: talked })).toEqual(['bartender', 'busker']);
      expect(dreaming({ bartender: talked, busker: talked })).toEqual(['bartender', 'busker']);
    });

    it('puts talked before held before seen, over the content order', () => {
      expect(dreaming({ bartender: held, busker: talked })).toEqual(['busker', 'bartender']);
      expect(dreaming({ bartender: seen, busker: held })).toEqual(['busker', 'bartender']);
    });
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

  it('takes only picks and walks while the song is written, and a pick again drops it', () => {
    const content = songContent();
    const { state } = intoTheDream(content);
    for (const command of [activate('flyer'), { type: 'enterWorld', world: 'street' }] as Command[]) {
      expect(apply(content, state, command).state).toBe(state);
    }
    // Walking stays free, so the player can reach picks further off (worlds spec, "Walking while the song is written").
    const walking = apply(content, state, { type: 'walk', to: { x: 200, y: 550 } }).state;
    expect(walking.walk).not.toBeNull();
    expect(walking.composing).toEqual(state.composing);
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

  // Requirement: a duet (schema 1.82): the player and a character take a line each, the player first.
  it('sings a duet a line each in turn, the player first', () => {
    const content = edited({
      'rooms/pub': (room) => {
        room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({
          verb: 'look',
          effects: [{ sing: 'An old one.', with: 'bartender' }],
        });
      },
    });
    const song = { picks: ['busker'], lines: ['a', 'b', 'c', 'd'] };
    const events = play(content, { ...newGame(content), room: 'pub', song }, [activate('bar')]).events;
    expect(events.flatMap((e) => (e.type === 'said' ? [[e.line, e.by]] : []))).toEqual([
      ['"a"', 'player'],
      ['"b"', 'bartender'],
      ['"c"', 'player'],
      ['"d"', 'bartender'],
    ]);
  });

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
            { x: 300, y: 540, pose: 'wobble' },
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

// Memories and scored songs (schema 1.48, #543, #544).
describe('memories and song quality (schema 1.48)', () => {
  const memorySpots = [
    { x: 250, y: 540 },
    { x: 450, y: 540 },
    { x: 650, y: 540 },
    { x: 850, y: 540 },
  ];

  const MEMORIES_KNOWLEDGE = {
    questions: [],
    knowledge: [
      {
        id: 'mem-coach',
        fact: 'Paws arrived in Punland on a rattling night coach.',
        memory: {
          name: 'The night coach',
          model: 'object/coach',
          reminisce: 'That rattling coach from Literal Village felt like the start of everything.',
          line: 'Got off the night coach with a suitcase and a tune.',
          tags: ['arrival', 'home'],
        },
      },
      {
        id: 'mem-crows',
        fact: 'The three crows turned Paws away at the pub.',
        memory: {
          name: 'The three crows',
          model: 'character/sheryl-caw',
          reminisce: 'Three pairs of sharp eyes telling me to earn my spot.',
          line: 'Three crows on the stage said a stray cat has to wait.',
          tags: ['crows', 'arrival'],
        },
      },
      {
        id: 'mem-string',
        fact: 'A guitar string snapped before the audition.',
        memory: {
          name: 'Snapped string',
          model: 'object/broken-guitar',
          reminisce: 'One sharp twang and my best chord went silent.',
          line: 'Five strings left on a guitar bent out of shape.',
          tags: ['arrival', 'guitar'],
        },
      },
      {
        id: 'mem-milk',
        fact: 'The bartender poured a quiet glass of milk after closing.',
        memory: {
          name: 'Glass of milk',
          model: 'object/glass-of-milk',
          reminisce: 'Warm milk at a quiet bar after the crowd cleared out.',
          line: 'A quiet glass of milk when the pub lights dim down low.',
          tags: ['quiet'],
        },
      },
    ],
  };

  function memorySongContent(extraCompose: Record<string, unknown> = {}): Content {
    const copy = structuredClone(files);
    copy['content/stats.json'].stats.push({ id: 'lyrics', name: 'Lyrics', start: 0, hidden: true });
    copy['content/knowledge.json'] = structuredClone(MEMORIES_KNOWLEDGE);
    // A "write" action at Paws's place to stay (street fixture) opens the dream.
    copy['content/rooms/street.json'].hotspots.push({
      id: 'notebook',
      name: 'Notebook',
      verb: 'Write in',
      target: { node: 'notebook' },
      walkTo: { x: 350, y: 550 },
      interactions: [{ verb: 'write', effects: [{ goTo: 'dream' }] }],
    });
    copy['content/rooms/dream.json'].onStart = [
      {
        effects: [
          { compose: 3, memories: true, quality: 'lyrics', spots: memorySpots, ...extraCompose },
          { sing: 'Fallback line.' },
          { set: 'wrote-memory-song', to: true },
        ],
      },
    ];
    return loadContent(copy);
  }

  it('supports schema 1.48 in SUPPORTED_SCHEMA', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(48);
  });

  it('scores three memories deterministically from affinity tags (1 to 5)', () => {
    // All three share 'arrival' -> 1 + 3 pairs + 1 triple = 5.
    expect(
      memoryTagScore([
        { tags: ['arrival', 'home'] },
        { tags: ['crows', 'arrival'] },
        { tags: ['guitar', 'arrival'] },
      ]),
    ).toBe(5);
    // Pairwise ring (a-b, b-c, c-a), no single tag in all three -> 1 + 3 + 0 = 4.
    expect(memoryTagScore([{ tags: ['a', 'b'] }, { tags: ['b', 'c'] }, { tags: ['c', 'a'] }])).toBe(4);
    // Two pairs share tags -> 1 + 2 = 3.
    expect(memoryTagScore([{ tags: ['a', 'b'] }, { tags: ['a'] }, { tags: ['b'] }])).toBe(3);
    // One pair shares a tag -> 1 + 1 = 2.
    expect(memoryTagScore([{ tags: ['a'] }, { tags: ['a'] }, { tags: ['b'] }])).toBe(2);
    // No shared tags -> 1.
    expect(memoryTagScore([{ tags: ['a'] }, { tags: ['b'] }, { tags: ['c'] }])).toBe(1);
    // Order-independent and case-insensitive.
    const a = memoryTagScore([{ tags: ['Crows'] }, { tags: ['crows', 'home'] }, { tags: ['Home'] }]);
    const b = memoryTagScore([{ tags: ['home'] }, { tags: ['CROWS'] }, { tags: ['HOME', 'crows'] }]);
    expect(a).toBe(3);
    expect(b).toBe(a);
  });

  it('compares memory sets regardless of order', () => {
    expect(sameMemories(['a', 'b', 'c'], ['c', 'a', 'b'])).toBe(true);
    expect(sameMemories(['a', 'b', 'c'], ['a', 'b', 'd'])).toBe(false);
  });

  it('shows learned memories in the dream, reminisces on click, and composes after Add to the song x3', () => {
    const content = memorySongContent();
    const start: GameState = { ...newGame(content), known: ['mem-coach', 'mem-crows', 'mem-string'] };
    const { state: dreaming, events: entered } = play(content, start, [{ type: 'enterWorld', world: 'dream' }]);

    expect(dreaming.composing).toMatchObject({
      need: 3,
      memories: true,
      quality: 'lyrics',
      candidates: ['mem-coach', 'mem-crows', 'mem-string'],
      picks: [],
    });
    expect(entered).toContainEqual({ type: 'entityMoved', hotspot: 'memory:mem-coach', from: memorySpots[0], to: memorySpots[0], ms: 0 });
    // Unlearned memory (mem-milk) is not present.
    const milkSpot = content.rooms.dream!.hotspots.find((h) => h.id === memoryHotspot('mem-milk'))!;
    expect(isPresent(content, dreaming, milkSpot)).toBe(false);

    // sceneView draws each memory with its authored 3D model and fit: true.
    const session = new GameSession(content, dreaming, { save: async () => {} });
    const view = sceneView(session);
    expect(view.entities.find((e) => e.hotspot === 'memory:mem-coach')).toMatchObject({
      model: 'object/coach',
      visible: true,
      fit: true,
    });

    // Clicking a memory makes Paws reminisce without adding it to the song.
    const rem = apply(content, dreaming, activate('memory:mem-coach'));
    expect(rem.events).toContainEqual({
      type: 'said',
      line: 'That rattling coach from Literal Village felt like the start of everything.',
      by: 'player',
    });
    expect(rem.state.composing?.focused).toBe('mem-coach');
    expect(rem.state.composing?.picks).toEqual([]);

    // Adding and removing before the 3rd memory works.
    const added1 = apply(content, rem.state, { type: 'songPick', memory: 'mem-coach' });
    expect(added1.state.composing?.picks).toEqual(['mem-coach']);
    expect(added1.events).toContainEqual({ type: 'songPicked', hotspot: 'memory:mem-coach', entity: 'mem-coach', picked: true });
    const removed1 = apply(content, added1.state, { type: 'songPick', memory: 'mem-coach' });
    expect(removed1.state.composing?.picks).toEqual([]);
    expect(removed1.events).toContainEqual({ type: 'songPicked', hotspot: 'memory:mem-coach', entity: 'mem-coach', picked: false });

    // Adding 3 memories asks the backend with facts and reminisce lines.
    const asked = play(content, removed1.state, [
      { type: 'songPick', memory: 'mem-coach' },
      { type: 'songPick', memory: 'mem-crows' },
      { type: 'songPick', memory: 'mem-string' },
    ]);
    expect(asked.state.composing).toMatchObject({ picks: ['mem-coach', 'mem-crows', 'mem-string'], asked: true });
    expect(asked.events.find((e) => e.type === 'songRequested')).toEqual({
      type: 'songRequested',
      picks: [],
      memories: [
        {
          id: 'mem-coach',
          name: 'The night coach',
          fact: 'Paws arrived in Punland on a rattling night coach.',
          reminisce: 'That rattling coach from Literal Village felt like the start of everything.',
        },
        {
          id: 'mem-crows',
          name: 'The three crows',
          fact: 'The three crows turned Paws away at the pub.',
          reminisce: 'Three pairs of sharp eyes telling me to earn my spot.',
        },
        {
          id: 'mem-string',
          name: 'Snapped string',
          fact: 'A guitar string snapped before the audition.',
          reminisce: 'One sharp twang and my best chord went silent.',
        },
      ],
    });

    // Model returns lyrics + score 4 -> adds 4 * SONG_QUALITY_FACTOR to lyrics and runs effects after compose.
    const lines = ['Night coach rolled into town', 'three crows looking down', 'snapped a string on the way', 'still I came here to play'];
    const sung = play(content, asked.state, [{ type: 'songComposed', lines, score: 4 }]);
    expect(sung.state.stats.lyrics).toBe(4 * SONG_QUALITY_FACTOR);
    expect(sung.state.song).toEqual({
      picks: ['mem-coach', 'mem-crows', 'mem-string'],
      memories: ['mem-coach', 'mem-crows', 'mem-string'],
      lines,
      score: 4,
      source: 'model',
      reason: 'All three memories share one thread of starting out.',
    });
    expect(sung.state.songs).toEqual([sung.state.song]);
    expect(sung.state.flags['wrote-memory-song']).toBe(true);
    expect(sung.events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).toEqual([
      '"Night coach rolled into town / three crows looking down"',
      '"snapped a string on the way / still I came here to play"',
    ]);
  });

  it('falls back to authored lines and deterministic tag score when AI fails or returns a malformed score', () => {
    const content = memorySongContent();
    const start: GameState = { ...newGame(content), known: ['mem-coach', 'mem-crows', 'mem-string'] };
    const dreaming = play(content, start, [{ type: 'enterWorld', world: 'dream' }]).state;
    const asked = play(content, dreaming, [
      { type: 'songPick', memory: 'mem-coach' },
      { type: 'songPick', memory: 'mem-crows' },
      { type: 'songPick', memory: 'mem-string' },
    ]).state;

    // Out-of-range score (6) -> treated as failure, falls back to authored lines + tag score (5).
    const badScore = apply(content, asked, { type: 'songComposed', lines: ['Ignored', 'lines'], score: 6 });
    const expectedLines = fallbackMemorySong(content, ['mem-coach', 'mem-crows', 'mem-string']);
    expect(expectedLines).toEqual([
      'Got off the night coach with a suitcase and a tune.',
      'Three crows on the stage said a stray cat has to wait.',
      'Five strings left on a guitar bent out of shape.',
    ]);
    expect(badScore.state.song).toEqual({
      picks: ['mem-coach', 'mem-crows', 'mem-string'],
      memories: ['mem-coach', 'mem-crows', 'mem-string'],
      lines: expectedLines,
      score: 5,
      source: 'fallback',
      reason: 'All three memories share one thread of starting out.',
    });
    expect(badScore.state.stats.lyrics).toBe(5 * SONG_QUALITY_FACTOR);

    // Offline (null) gives the exact same deterministic song and score.
    const offline = apply(content, asked, { type: 'songComposed', lines: null, score: null });
    expect(offline.state.song).toEqual(badScore.state.song);
    expect(offline.state.stats.lyrics).toBe(5 * SONG_QUALITY_FACTOR);
  });

  it('reuses memories freely via the write verb, adds 0 for repeat sets, adds for new combinations, and sings the latest', () => {
    const content = memorySongContent();
    const start: GameState = { ...newGame(content), act: 'two', known: ['mem-coach', 'mem-crows', 'mem-string', 'mem-milk'] };

    // Use the "write" action at the place to stay -> opens dream and composes Song 1.
    const firstDream = play(content, start, [activate('notebook')]);
    expect(firstDream.state.room).toBe('dream');
    expect(firstDream.state.composing?.candidates).toEqual(['mem-coach', 'mem-crows', 'mem-string', 'mem-milk']);
    const after1 = play(content, firstDream.state, [
      { type: 'songPick', memory: 'mem-coach' },
      { type: 'songPick', memory: 'mem-crows' },
      { type: 'songPick', memory: 'mem-string' },
      { type: 'songComposed', lines: ['Song one A', 'Song one B'], score: 4 },
    ]).state;
    expect(after1.stats.lyrics).toBe(4 * SONG_QUALITY_FACTOR);

    // Go back to street and click "write" again -> same three memories in different order add 0!
    const backStreet = play(content, after1, [{ type: 'enterWorld', world: 'street' }]).state;
    const secondDream = play(content, backStreet, [activate('notebook')]).state;
    // Memories used in Song 1 are still available.
    expect(secondDream.composing?.candidates).toContain('mem-coach');
    const after2 = play(content, secondDream, [
      { type: 'songPick', memory: 'mem-string' },
      { type: 'songPick', memory: 'mem-coach' },
      { type: 'songPick', memory: 'mem-crows' },
      { type: 'songComposed', lines: ['Repeat A', 'Repeat B'], score: 5 },
    ]).state;
    expect(after2.stats.lyrics).toBe(4 * SONG_QUALITY_FACTOR); // +0!
    expect(after2.songs).toHaveLength(2);

    // Third song reuses two memories + a new one (mem-milk) -> adds its score!
    const thirdDream = play(content, play(content, after2, [{ type: 'enterWorld', world: 'street' }]).state, [activate('notebook')]).state;
    const after3 = play(content, thirdDream, [
      { type: 'songPick', memory: 'mem-coach' },
      { type: 'songPick', memory: 'mem-crows' },
      { type: 'songPick', memory: 'mem-milk' },
      { type: 'songComposed', lines: ['Song three A', 'Song three B'], score: 3 },
    ]);
    expect(after3.state.stats.lyrics).toBe((4 + 3) * SONG_QUALITY_FACTOR);
    expect(after3.state.songs).toHaveLength(3);
    expect(after3.state.song?.lines).toEqual(['Song three A', 'Song three B']);
    expect(after3.events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).toContain('"Song three A / Song three B"');
  });

  it('offers the most recent memories when more are known than spots', () => {
    const threeSpots = memorySpots.slice(0, 3);
    const content = memorySongContent({ spots: threeSpots });
    const composeEffect = content.rooms.dream!.onStart![0]!.effects[0]!;
    if (!('compose' in composeEffect)) throw new Error('expected compose effect');
    // 4 known memories, only 3 spots -> drops the oldest (mem-coach) so the newest (mem-milk) appears.
    expect(
      memoryCandidates(content, { known: ['mem-coach', 'mem-crows', 'mem-string', 'mem-milk'] }, 'dream', composeEffect),
    ).toEqual(['mem-crows', 'mem-string', 'mem-milk']);

    const start: GameState = { ...newGame(content), known: ['mem-coach', 'mem-crows', 'mem-string', 'mem-milk'] };
    const { state: dreaming } = play(content, start, [{ type: 'enterWorld', world: 'dream' }]);
    expect(dreaming.composing?.candidates).toEqual(['mem-crows', 'mem-string', 'mem-milk']);
    expect(isPresent(content, dreaming, content.rooms.dream!.hotspots.find((h) => h.id === memoryHotspot('mem-milk'))!)).toBe(true);
    expect(isPresent(content, dreaming, content.rooms.dream!.hotspots.find((h) => h.id === memoryHotspot('mem-coach'))!)).toBe(false);
  });

  it('says needMore, skips compose, and runs remaining effects so a write interaction with 2 memories does not strand the player', () => {
    const copy = structuredClone(files);
    copy['content/worlds.json'].worlds = copy['content/worlds.json'].worlds.map((w: Record<string, unknown>) =>
      w.id === 'dream' ? { ...w, locked: 'Not yet.' } : w,
    );
    copy['content/stats.json'].stats.push({ id: 'lyrics', name: 'Lyrics', start: 0, hidden: true });
    copy['content/knowledge.json'] = structuredClone(MEMORIES_KNOWLEDGE);
    copy['content/rooms/street.json'].hotspots.push({
      id: 'notebook',
      name: 'Notebook',
      verb: 'Write in',
      target: { node: 'notebook' },
      walkTo: { x: 350, y: 550 },
      interactions: [{ verb: 'write', effects: [{ goTo: 'dream' }] }],
    });
    copy['content/rooms/dream.json'].onStart = [
      {
        effects: [
          { compose: 3, memories: true, quality: 'lyrics', spots: memorySpots },
          { sing: 'Should not sing.' },
          { goBack: true },
        ],
      },
    ];
    const content = loadContent(copy);
    const start: GameState = { ...newGame(content), known: ['mem-coach', 'mem-crows'] };
    const { state, events } = play(content, start, [activate('notebook')]);
    expect(state.composing).toBeUndefined();
    expect(state.song).toBeNull();
    // Returned out of the dream via goBack, not stranded inside it.
    expect(state.room).toBe('street');
    expect(events).toContainEqual({ type: 'said', line: DEFAULT_NEED_MORE, by: 'player' });
    expect(events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).not.toContain('Should not sing.');
  });

  it('uses an authored needMore line on compose when fewer than 3 memories are known', () => {
    const content = memorySongContent({ needMore: 'Need a few more stories first.' });
    const start: GameState = { ...newGame(content), known: ['mem-coach', 'mem-crows'] };
    const { state, events } = play(content, start, [{ type: 'enterWorld', world: 'dream' }]);
    expect(state.composing).toBeUndefined();
    expect(state.flags['wrote-memory-song']).toBe(true);
    expect(events).toContainEqual({ type: 'said', line: 'Need a few more stories first.', by: 'player' });
    expect(events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).not.toContain('Fallback line.');
  });

  it('saves and resumes songs[] with score, memories and source', () => {
    const content = memorySongContent();
    const song1 = { picks: ['mem-coach', 'mem-crows', 'mem-string'], memories: ['mem-coach', 'mem-crows', 'mem-string'], lines: ['a', 'b'], score: 4, source: 'model' as const };
    const song2 = { picks: ['mem-coach', 'mem-crows', 'mem-milk'], memories: ['mem-coach', 'mem-crows', 'mem-milk'], lines: ['c', 'd'], score: 2, source: 'fallback' as const };
    const state: GameState = { ...newGame(content), song: song2, songs: [song1, song2] };
    const save = toSave(state, content);
    expect(save.songs).toEqual([song1, song2]);
    expect(isSaveGame({ ...save, savedAt: 'now' })).toBe(true);
    expect(isSaveGame({ ...save, savedAt: 'now', songs: [{ ...song1, score: 9 }] })).toBe(false);
    expect(isSaveGame({ ...save, savedAt: 'now', songs: [{ ...song1, source: 'guess' }] })).toBe(false);
    const resumed = fromSave(save, content);
    expect(resumed.songs).toEqual([song1, song2]);
    expect(resumed.song).toEqual(song2);
  });

  it('validates Knowledge.memory, memories compose, quality stat, and memory models', () => {
    const withDream = (composeEffect: Record<string, unknown>, statsExtra: object[] = []) =>
      validateContent({
        ...files,
        'content/stats.json': { stats: [...files['content/stats.json'].stats, { id: 'lyrics', name: 'Lyrics', start: 0, hidden: true }, ...statsExtra] },
        'content/knowledge.json': structuredClone(MEMORIES_KNOWLEDGE),
        'content/rooms/dream.json': { ...files['content/rooms/dream.json'], onStart: [{ effects: [composeEffect] }] },
      });

    expect(withDream({ compose: 3, memories: true, quality: 'lyrics', needMore: 'Not enough yet.', spots: memorySpots })).toEqual([]);
    // compose must be 3 when memories: true
    expect(withDream({ compose: 2, memories: true, spots: memorySpots })).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/dream.json', field: 'onStart[0].effects[0].compose' }),
    );
    // quality must be a known, non-sumOf stat and only with memories: true
    expect(withDream({ compose: 3, memories: true, quality: 'nope', spots: memorySpots })).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/dream.json', field: 'onStart[0].effects[0].quality' }),
    );
    expect(withDream({ compose: 3, memories: true, quality: 'total', spots: memorySpots }, [{ id: 'total', name: 'Total', sumOf: ['lyrics'] }])).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/dream.json', field: 'onStart[0].effects[0].quality' }),
    );
    expect(withDream({ compose: 2, essentials: ['busker', 'flyer'], quality: 'lyrics', spots: memorySpots })).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/dream.json', field: 'onStart[0].effects[0].quality' }),
    );
    // needMore goes only with memories: true and must be non-empty text
    expect(withDream({ compose: 2, essentials: ['busker', 'flyer'], needMore: 'More!', spots: memorySpots })).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/dream.json', field: 'onStart[0].effects[0].needMore' }),
    );
    expect(withDream({ compose: 3, memories: true, needMore: '   ', spots: memorySpots })).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/dream.json', field: 'onStart[0].effects[0].needMore' }),
    );
    // Cross-world goTo exemption for write interactions is limited to the dream world
    const streetWithExit = (verb: string, goTo: string) => {
      const copy = structuredClone(files);
      copy['content/rooms/street.json'].hotspots.push({
        id: 'desk',
        name: 'Desk',
        verb: 'Write at',
        target: { node: 'desk' },
        walkTo: { x: 350, y: 550 },
        interactions: [{ verb, effects: [{ goTo }] }],
      });
      return validateContent(copy);
    };
    expect(streetWithExit('write', 'dream')).toEqual([]);
    expect(streetWithExit('write', 'feed')).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/street.json', field: expect.stringContaining('.goTo') }),
    );
    expect(streetWithExit('use', 'dream')).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/street.json', field: expect.stringContaining('.goTo') }),
    );
    // Asset validator checks Knowledge.memory.model exists and is a character or object (not a scene)
    const content = loadContent();
    const withBadModel: Content = {
      ...content,
      knowledge: {
        ...content.knowledge,
        'bad-missing': {
          id: 'bad-missing' as any,
          answers: [],
          fact: 'f',
          line: 'l',
          memory: { model: 'object/no-such-model', reminisce: 'r', line: 'l', tags: [] },
        },
        'bad-scene': {
          id: 'bad-scene' as any,
          answers: [],
          fact: 'f',
          line: 'l',
          memory: { model: 'scene/dream', reminisce: 'r', line: 'l', tags: [] },
        },
      },
    };
    const assetIssues = validateAssets(registryFile, withBadModel, modelFiles);
    expect(assetIssues).toContainEqual(expect.objectContaining({ file: 'content/knowledge.json', field: 'knowledge[id=bad-missing].memory.model' }));
    expect(assetIssues).toContainEqual(expect.objectContaining({ file: 'content/knowledge.json', field: 'knowledge[id=bad-scene].memory.model' }));
  });

  it('counts writing a song via write -> dream as one story step / week action, and 0 when fewer than 3 memories', () => {
    const content = memorySongContent();
    const tooFew: GameState = { ...newGame(content), act: 'two', known: ['mem-coach', 'mem-crows'] };
    const refused = play(content, tooFew, [activate('notebook')]);
    expect(refused.state.steps).toBe(0);

    const ready: GameState = { ...newGame(content), act: 'two', known: ['mem-coach', 'mem-crows', 'mem-string'] };
    const inDream = play(content, ready, [activate('notebook')]).state;
    expect(inDream.steps).toBe(0);
    const done = play(content, inDream, [
      { type: 'songPick', memory: 'mem-coach' },
      { type: 'songPick', memory: 'mem-crows' },
      { type: 'songPick', memory: 'mem-string' },
      { type: 'songComposed', lines: ['Line A', 'Line B'], score: 4 },
    ]).state;
    expect(done.steps).toBe(1);
    expect(done.stamps?.stats?.lyrics?.step).toBe(1);
  });
});
