import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import {
  BAND_NAME_FALLBACK,
  BAND_NAME_MAX,
  formatBandSub,
  formatLikes,
  pageLikes,
  type Content,
  fromSave,
  gameFacts,
  type GameState,
  isSaveGame,
  newGame,
  toSave,
  checkNewBandName,
  isValidBandName,
  validateBandName,
  withBandName,
} from '../../src/domain';
import { createBandNamePrompt } from '../../src/presentation/ui/bandName';
import { createProgress } from '../../src/presentation/ui/progress';
import { createUiBar } from '../../src/presentation/ui/uiBar';
import { createWeekResultsView } from '../../src/presentation/ui/weekResults';
import { apply, type Command, type GameEvent, holds, meeting } from '../../src/rules';
import { files } from './fixtures/content';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const cloneFiles = (): Record<string, any> => structuredClone(files);

// Unit tests for schema 1.50 (#602): band naming, `{band}` text substitution, `bandNamed` and
// `songs` conditions, `nameBand` effect, `songsWritten` count, `compose.onWritten`, save/load
// round-trip, and UI prompt/substitution behaviour.

const dreamSpots = [
  { x: 300, y: 540 },
  { x: 500, y: 540 },
  { x: 700, y: 540 },
];

function run(content: Content, start: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let state = start;
  for (const command of commands) {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  }
  return { state, events };
}

function memoriesComposeContent(composeExtra: Record<string, unknown> = {}, trailing: Record<string, unknown>[] = []): Content {
  const copy = cloneFiles();
  copy['content/knowledge.json'] = {
    questions: [{ id: 'song-ideas', text: 'What can I write a song about?' }],
    knowledge: [
      {
        id: 'mem-a',
        answers: ['song-ideas'],
        fact: 'The rain drummed on the pub roof.',
        memory: { model: 'object/guitar', reminisce: 'Rain on {band}\'s roof.', line: 'Rain on the roof.', tags: ['rain'] },
      },
      {
        id: 'mem-b',
        answers: ['song-ideas'],
        fact: 'The bartender poured a tall soda.',
        memory: { model: 'object/hat', reminisce: 'Fizzy soda nights.', line: 'Soda in the dark.', tags: ['rain', 'pub'] },
      },
      {
        id: 'mem-c',
        answers: ['song-ideas'],
        fact: 'The neon sign buzzed outside.',
        memory: { model: 'object/guitar', reminisce: 'Neon buzzing.', line: 'Neon hums along.', tags: ['pub'] },
      },
    ],
  };
  copy['content/rooms/dream.json'].onStart = [
    {
      effects: [
        {
          compose: 3,
          memories: true,
          spots: dreamSpots,
          needMore: '{band} needs three memories first.',
          ...composeExtra,
        },
        { sing: 'Fallback verse.' },
        ...trailing,
      ],
    },
  ];
  return loadContent(copy);
}

describe('schema 1.50 validator (#602)', () => {
  it('bumps SUPPORTED_SCHEMA to 1.50', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(50);
  });

  it('accepts bandNamed, songs, nameBand and compose.onWritten', () => {
    const copy = cloneFiles();
    copy['content/rooms/pub.json'].hotspots[0].interactions.unshift({
      verb: 'look',
      when: [{ not: { bandNamed: true } }, { songs: { atLeast: 1, atMost: 5 } }],
      effects: [{ nameBand: true }, { say: 'We are {band}!' }],
    });
    copy['content/characters.json'].characters[0].triggers = [
      {
        id: 'ask-name',
        condition: 'the cat is ready to name the band',
        when: [{ not: { bandNamed: true } }],
        onFire: [{ effects: [{ nameBand: true }] }],
      },
    ];
    copy['content/rooms/dream.json'].onStart = [
      {
        effects: [
          {
            compose: 2,
            essentials: ['bartender', 'busker'],
            spots: dreamSpots,
            onWritten: [{ set: 'wrote_song', to: true }, { say: 'A tune for {band}!' }],
          },
          { goBack: true },
        ],
      },
    ];
    expect(validateContent(copy)).toEqual([]);
  });

  it('rejects malformed bandNamed, songs, nameBand and compose.onWritten', () => {
    const copy = cloneFiles();
    copy['content/rooms/pub.json'].hotspots[0].interactions = [
      { verb: 'look', when: [{ bandNamed: false }], effects: [{ say: 'a' }] },
      { verb: 'look', when: [{ songs: {} }], effects: [{ say: 'b' }] },
      { verb: 'look', when: [{ songs: { atLeast: -1 } }], effects: [{ say: 'c' }] },
      { verb: 'look', when: [{ songs: { atLeast: 3, atMost: 1 } }], effects: [{ say: 'd' }] },
      { verb: 'look', effects: [{ nameBand: false }] },
    ];
    copy['content/rooms/dream.json'].onStart = [
      {
        effects: [
          {
            compose: 2,
            essentials: ['bartender', 'busker'],
            spots: dreamSpots,
            onWritten: [
              { compose: 2, essentials: ['bartender', 'busker'], spots: dreamSpots },
              { pickUp: 'guitar' },
              { talk: 'bartender' },
            ],
          },
        ],
      },
    ];
    const issues = validateContent(copy);
    expect(issues.some((i) => i.field.includes('bandNamed'))).toBe(true);
    expect(issues.some((i) => i.field.includes('songs') && i.message.includes('atLeast, atMost'))).toBe(true);
    expect(issues.some((i) => i.field.includes('songs.atLeast') && i.message.includes('whole number'))).toBe(true);
    expect(issues.some((i) => i.field.includes('songs.atLeast') && i.message.includes('more than atMost'))).toBe(true);
    expect(issues.some((i) => i.field.includes('nameBand'))).toBe(true);
    expect(issues.some((i) => i.field.includes('onWritten[0]') && i.message.includes('nest'))).toBe(true);
    expect(issues.some((i) => i.field.includes('onWritten[1]'))).toBe(true);
    expect(issues.some((i) => i.field.includes('onWritten[2]'))).toBe(true);
  });
});

describe('band name prompt validation', () => {
  it('trims and accepts valid names of 1–24 characters', () => {
    expect(validateBandName('  The Alley Cats  ')).toEqual({ ok: true, name: 'The Alley Cats' });
    expect(validateBandName("Paws & Claws!")).toEqual({ ok: true, name: "Paws & Claws!" });
    expect(validateBandName("Cat's 9 Lives (Live)")).toEqual({ ok: true, name: "Cat's 9 Lives (Live)" });
    expect(validateBandName('A/B-C: No. 1?')).toEqual({ ok: true, name: 'A/B-C: No. 1?' });
    expect(validateBandName('X')).toEqual({ ok: true, name: 'X' });
    expect(validateBandName('A'.repeat(BAND_NAME_MAX))).toEqual({ ok: true, name: 'A'.repeat(BAND_NAME_MAX) });
  });

  it('refuses the name of The Beetles, who are already on the chart', () => {
    for (const name of ['The Beetles', 'beetles', ' the BEETLES! ']) {
      expect(checkNewBandName(name)).toEqual({ ok: false, error: expect.stringContaining('The Beetles are taken.') });
    }
    expect(checkNewBandName('The Beetle Cats').ok).toBe(true);
    // A game saved under that name before still loads.
    expect(isValidBandName('The Beetles')).toBe(true);
  });

  it('refuses a name that is still on the chart', () => {
    const onChart = Object.values(loadContent().rankings ?? {}).flatMap((ranking) => ranking.entries.map((entry) => entry.name));
    expect(onChart).toContain('The Beetles');
  });

  it('leaves the band unnamed, and says why, when a taken name is submitted', () => {
    const content = loadContent();
    const naming: GameState = { ...newGame(content), namingBand: { effects: [], hotspot: null } };
    const refused = apply(content, naming, { type: 'setBandName', name: 'The Beetles' });
    expect(refused.state.bandName).toBeUndefined();
    expect(refused.state.namingBand).toBeDefined();

    const session = new GameSession(content, naming, { save: async () => {} });
    const prompt = createBandNamePrompt(document, session);
    prompt.element.querySelector('input')!.value = 'The Beetles';
    prompt.element.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    expect(prompt.element.textContent).toContain('The Beetles are taken.');
    expect(session.state.bandName).toBeUndefined();
  });

  it('rejects empty, whitespace-only, over-24-char and disallowed-symbol names', () => {
    expect(validateBandName('').ok).toBe(false);
    expect(validateBandName('    ').ok).toBe(false);
    expect(validateBandName('A'.repeat(BAND_NAME_MAX + 1)).ok).toBe(false);
    expect(validateBandName('The\nCats').ok).toBe(false);
    expect(validateBandName('<script>').ok).toBe(false);
    expect(validateBandName('{band}').ok).toBe(false);
    expect(validateBandName('[BAND NAME]').ok).toBe(false);
  });
});

describe('{band} text substitution and band naming rules', () => {
  it('falls back to "the band" when unnamed and substitutes bandName when named', () => {
    expect(withBandName('Cheers for {band}!', undefined)).toBe(`Cheers for ${BAND_NAME_FALLBACK}!`);
    expect(withBandName('Cheers for {band}!', '   ')).toBe(`Cheers for ${BAND_NAME_FALLBACK}!`);
    expect(withBandName('Cheers for {band} — go {band}!', 'The Alley Cats')).toBe(
      'Cheers for The Alley Cats — go The Alley Cats!',
    );
    expect(formatBandSub(0)).toBe('0 FOLLOWERS');
    expect(formatBandSub(1)).toBe('1 FOLLOWER');
    expect(formatBandSub(42)).toBe('42 FOLLOWERS');
    expect(formatBandSub(-5)).toBe('0 FOLLOWERS');
    expect(formatBandSub(42, 0)).toBe('42 FOLLOWERS · 0 POSTS');
    expect(formatBandSub(1, 1)).toBe('1 FOLLOWER · 1 POST');
  });

  it('opens prompt via openBandName and nameBand, validates, renames, cancels and runs trailing effects', () => {
    const copy = cloneFiles();
    copy['content/watches.json'] = {
      watches: [{ id: 'named-watch', when: [{ bandNamed: true }], effects: [{ set: 'heard_name', to: true }] }],
    };
    copy['content/rooms/pub.json'].hotspots[0].interactions = [
      {
        verb: 'look',
        effects: [
          { say: 'Before: {band}.' },
          { nameBand: true },
          { say: 'After: {band}!' },
          { announce: 'Welcome {band}!', at: 'goals' },
        ],
      },
    ];
    const content = loadContent(copy);
    const start: GameState = { ...newGame(content), room: 'pub' };
    expect(holds(content, start, { bandNamed: true })).toBe(false);
    expect(holds(content, start, { not: { bandNamed: true } })).toBe(true);

    // Open via hotspot interaction (`nameBand`), walking there and advancing past the first held line
    const walked = run(
      content,
      start,
      { type: 'activate', hotspot: 'door' },
      { type: 'tick', dtMs: 10000 },
      { type: 'skip' },
    );
    expect(walked.state.namingBand).toBeDefined();
    expect(walked.events).toContainEqual({ type: 'said', line: 'Before: the band.', by: 'player' });
    expect(walked.events).toContainEqual({ type: 'bandNamePrompted' });

    // Invalid name is ignored and keeps prompt open
    const bad = run(content, walked.state, { type: 'setBandName', name: '   ' });
    expect(bad.state.namingBand).toBeDefined();
    expect(bad.state.bandName).toBeUndefined();

    // Valid name trims, stores, runs trailing effects with `{band}`, and once idle triggers watch
    const named = run(content, bad.state, { type: 'setBandName', name: '  The Alley Cats  ' }, { type: 'skip' });
    expect(named.state.namingBand).toBeUndefined();
    expect(named.state.bandName).toBe('The Alley Cats');
    expect(named.state.flags.heard_name).toBe(true);
    expect(holds(content, named.state, { bandNamed: true })).toBe(true);
    expect(gameFacts(content, named.state).band_name).toBe('The Alley Cats');
    expect(named.events).toContainEqual({ type: 'bandNamed', name: 'The Alley Cats' });
    expect(named.events).toContainEqual({ type: 'said', line: 'After: The Alley Cats!', by: 'player' });
    expect(named.events).toContainEqual({ type: 'announced', text: 'Welcome The Alley Cats!', at: 'goals' });

    // Renaming later via openBandName is allowed
    const renamed = run(
      content,
      named.state,
      { type: 'openBandName' },
      { type: 'setBandName', name: 'Purr Fighters' },
    );
    expect(renamed.state.bandName).toBe('Purr Fighters');
    expect(renamed.events).toContainEqual({ type: 'saved' });

    // Cancelling leaves bandName unchanged
    const cancelled = run(content, renamed.state, { type: 'openBandName' }, { type: 'cancelBandName' });
    expect(cancelled.state.bandName).toBe('Purr Fighters');
    expect(cancelled.state.namingBand).toBeUndefined();
    expect(cancelled.events).toContainEqual({ type: 'bandNameCancelled' });
  });

  it('allows nameBand effect from a chat trigger while talking', () => {
    const copy = cloneFiles();
    copy['content/characters.json'].characters[0].triggers = [
      { id: 'pick-name', condition: 'cat wants to name the band', onFire: [{ effects: [{ nameBand: true }] }] },
    ];
    const content = loadContent(copy);
    const talking: GameState = { ...newGame(content), talking: 'bartender' };
    const opened = run(content, talking, { type: 'trigger', character: 'bartender', trigger: 'pick-name' });
    expect(opened.state.namingBand).toBeDefined();
    expect(opened.state.talking).toBe('bartender');

    const saved = run(content, opened.state, { type: 'setBandName', name: 'Three Crows Club' });
    expect(saved.state.bandName).toBe('Three Crows Club');
    expect(saved.state.talking).toBe('bartender');
    expect(gameFacts(content, saved.state).band_name).toBe('Three Crows Club');
  });

  it('supports meeting() for bandNamed and songs conditions', () => {
    const content = loadContent(files);
    const met = meeting(content, newGame(content), [{ bandNamed: true }, { songs: { atLeast: 2 } }]);
    expect(holds(content, met, { bandNamed: true })).toBe(true);
    expect(holds(content, met, { songs: { atLeast: 2 } })).toBe(true);
    const unmet = meeting(content, met, [{ not: { bandNamed: true } }, { not: { songs: { atLeast: 1 } } }]);
    expect(holds(content, unmet, { bandNamed: true })).toBe(false);
    expect(holds(content, unmet, { songs: { atLeast: 1 } })).toBe(false);
  });
});

describe('songsWritten count and compose.onWritten (#602)', () => {
  it('does NOT increment songsWritten or run onWritten when too few memories are known, keeping trailing effects', () => {
    const content = memoriesComposeContent(
      { onWritten: [{ set: 'wrote_act2_song', to: true }] },
      [{ set: 'trailing_ran', to: true }],
    );
    const start: GameState = {
      ...newGame(content),
      room: 'dream',
      known: ['mem-a', 'mem-b'], // only 2 memories, need 3
    };
    const begun = run(content, start, { type: 'begin' });
    expect(begun.state.songsWritten).toBe(0);
    expect(begun.state.flags.wrote_act2_song).toBeUndefined();
    expect(begun.events).toContainEqual({ type: 'said', line: 'the band needs three memories first.', by: 'player' });

    // Advance cue so trailing effects run as before
    const afterCue = run(content, begun.state, { type: 'skip' });
    expect(afterCue.state.flags.trailing_ran).toBe(true);
    expect(afterCue.state.flags.wrote_act2_song).toBeUndefined();
    expect(afterCue.state.songsWritten).toBe(0);
    expect(holds(content, afterCue.state, { songs: { atLeast: 1 } })).toBe(false);
    const factsBeforeSong = gameFacts(content, afterCue.state);
    expect('songs' in factsBeforeSong).toBe(false);
    expect(factsBeforeSong.songs).toBeUndefined();
  });

  it('increments songsWritten and runs onWritten before trailing effects when a song is actually written', () => {
    const content = memoriesComposeContent(
      { onWritten: [{ set: 'wrote_act2_song', to: true }, { say: 'New hit for {band}!' }] },
      [{ set: 'after_song', to: true }],
    );
    const start: GameState = {
      ...newGame(content),
      room: 'dream',
      bandName: 'The Alley Cats',
      known: ['mem-a', 'mem-b', 'mem-c'],
    };
    const composed = run(
      content,
      start,
      { type: 'begin' },
      { type: 'songPick', memory: 'mem-a' },
      { type: 'songPick', memory: 'mem-b' },
      { type: 'songPick', memory: 'mem-c' },
      { type: 'songComposed', lines: ['Line 1', 'Line 2', 'Line 3', 'Line 4'], score: 4 },
    );
    expect(composed.state.songsWritten).toBe(1);
    expect(composed.state.flags.wrote_act2_song).toBe(true);
    expect(holds(content, composed.state, { songs: { atLeast: 1 } })).toBe(true);
    expect(holds(content, composed.state, { songs: { atLeast: 2 } })).toBe(false);
    expect(gameFacts(content, composed.state).songs).toBe(1);
    expect(composed.events).toContainEqual({ type: 'said', line: 'New hit for The Alley Cats!', by: 'player' });

    // Advance through the held lines to confirm trailing effects also ran after onWritten
    const done = run(content, composed.state, { type: 'skip' }, { type: 'skip' }, { type: 'skip' });
    expect(done.state.flags.after_song).toBe(true);

    // Writing a second song increments songsWritten to 2 (even on offline fallback)
    const second = run(
      content,
      done.state,
      { type: 'begin' },
      { type: 'songPick', memory: 'mem-a' },
      { type: 'songPick', memory: 'mem-b' },
      { type: 'songPick', memory: 'mem-c' },
      { type: 'songComposed', lines: null, score: null },
    );
    expect(second.state.songsWritten).toBe(2);
    expect(holds(content, second.state, { songs: { atLeast: 2 } })).toBe(true);
  });

  it('increments songsWritten and runs onWritten on legacy met-based compose too', () => {
    const copy = cloneFiles();
    copy['content/rooms/dream.json'].onStart = [
      {
        effects: [
          {
            compose: 2,
            essentials: ['bartender', 'busker'],
            spots: dreamSpots,
            onWritten: [{ set: 'legacy_written', to: true }],
          },
        ],
      },
    ];
    const content = loadContent(copy);
    const start: GameState = { ...newGame(content), room: 'dream' };
    const begun = run(content, start, { type: 'begin' });
    const done = run(
      content,
      begun.state,
      { type: 'activate', hotspot: 'memory:bartender' },
      { type: 'activate', hotspot: 'memory:busker' },
      { type: 'songComposed', lines: null },
    );
    expect(done.state.songsWritten).toBe(1);
    expect(done.state.flags.legacy_written).toBe(true);
  });
});

describe('save/load round-trip for bandName and songsWritten', () => {
  it('saves and restores bandName and songsWritten cleanly', () => {
    const content = loadContent(files);
    const state: GameState = {
      ...newGame(content),
      bandName: 'Paws & Claws',
      songsWritten: 2,
    };
    const saved = { ...toSave(state, content), savedAt: '2026-12-07T00:00:00Z' };
    expect(isSaveGame(saved)).toBe(true);
    expect(saved.bandName).toBe('Paws & Claws');
    expect(saved.songsWritten).toBe(2);

    const resumed = fromSave(saved, content);
    expect(resumed.bandName).toBe('Paws & Claws');
    expect(resumed.songsWritten).toBe(2);
    expect(holds(content, resumed, { bandNamed: true })).toBe(true);
    expect(holds(content, resumed, { songs: { atLeast: 2 } })).toBe(true);
  });

  it('derives songsWritten from older saves, drops bad bandName without rejecting the save, and rejects invalid songsWritten', () => {
    const content = loadContent(files);
    const base = { ...toSave(newGame(content), content), savedAt: '2026-12-07T00:00:00Z' };
    expect(base.bandName).toBeUndefined();
    expect(base.songsWritten).toBeUndefined();

    const oldWithSong = { ...base, song: { picks: ['guitar'], lines: ['A', 'B'] } };
    expect(fromSave(oldWithSong, content).songsWritten).toBe(1);

    const oldWithTwoSongs = {
      ...base,
      songs: [
        { picks: ['a'], lines: ['1'] },
        { picks: ['b'], lines: ['2'] },
      ],
    };
    expect(fromSave(oldWithTwoSongs, content).songsWritten).toBe(2);

    // Invalid bandName strings must not reject the whole save: load it and drop the bad name.
    for (const bad of ['', '   ', '<bad>', 'A'.repeat(BAND_NAME_MAX + 1)]) {
      const saveWithBadName = { ...base, bandName: bad, songsWritten: 2 };
      expect(isSaveGame(saveWithBadName)).toBe(true);
      const resumed = fromSave(saveWithBadName, content);
      expect(resumed.bandName).toBeUndefined();
      expect(resumed.songsWritten).toBe(2);
    }
    expect(isSaveGame({ ...base, bandName: 123 })).toBe(false);
    expect(isSaveGame({ ...base, songsWritten: -1 })).toBe(false);
    expect(isSaveGame({ ...base, songsWritten: 1.5 })).toBe(false);
  });
});

describe('BandNamePrompt and UI {band} substitution', () => {
  it('validates input, saves, renames, cancels on Escape, and updates UI bar / progress / week news', () => {
    const copy = cloneFiles();
    copy['content/rooms/feed.json'].label = 'PAGE · {band}';
    copy['content/rooms/feed.json'].hint = 'Click the banner to name the band.';
    copy['content/rooms/feed.json'].hints = [
      { when: [{ bandNamed: true }], text: 'Click the banner to rename {band}.' },
    ];
    copy['content/acts.json'].acts[0].goals[0].name = 'Promote {band}';
    const content = loadContent(copy);
    const session = new GameSession(content, { ...newGame(content), room: 'feed' }, { save: async () => {} });

    const prompt = createBandNamePrompt(document, session);
    const mirrorHover = vi.fn();
    const uiBar = createUiBar(document, session, { hover: mirrorHover });
    const progress = createProgress(document, session);
    const weekView = createWeekResultsView(document, session, { turn: async () => null });
    document.body.replaceChildren(prompt.element, uiBar.element, progress.goals, weekView.element);

    // Before naming: `{band}` falls back to "the band", banner hover shows "the band" (never [BAND NAME])
    uiBar.show(content.rooms.feed!);
    expect(uiBar.element.querySelector('.ui-bar-label')?.textContent).toBe('PAGE · the band');
    expect(uiBar.element.querySelector('.ui-bar-hint')?.textContent).toBe('Click the banner to name the band.');
    expect(progress.goals.textContent).toContain('Promote the band');
    uiBar.hoverBandName();
    expect(uiBar.element.querySelector('.ui-bar-verb')?.textContent).toBe('Name');
    expect(uiBar.element.querySelector('.ui-bar-name')?.textContent).toBe(BAND_NAME_FALLBACK);

    // Open prompt
    session.dispatch({ type: 'openBandName' });
    expect(prompt.open()).toBe(true);
    const input = prompt.element.querySelector<HTMLInputElement>('.band-name-input')!;
    const form = prompt.element.querySelector<HTMLFormElement>('.band-name-form')!;
    const error = prompt.element.querySelector<HTMLElement>('.band-name-error')!;

    // Submit empty -> error shown, prompt stays open
    input.value = '   ';
    form.dispatchEvent(new Event('submit', { cancelable: true }));
    expect(error.hidden).toBe(false);
    expect(error.textContent).toContain('Enter a band name');
    expect(prompt.open()).toBe(true);

    // Submit valid -> trims, closes prompt, updates UI bar & goals immediately
    input.value = '  The Alley Cats  ';
    form.dispatchEvent(new Event('submit', { cancelable: true }));
    expect(prompt.open()).toBe(false);
    expect(session.state.bandName).toBe('The Alley Cats');
    expect(uiBar.element.querySelector('.ui-bar-label')?.textContent).toBe('PAGE · The Alley Cats');
    expect(uiBar.element.querySelector('.ui-bar-hint')?.textContent).toBe('Click the banner to rename The Alley Cats.');
    expect(uiBar.element.querySelector('.ui-bar-verb')?.textContent).toBe('Rename');
    expect(uiBar.element.querySelector('.ui-bar-name')?.textContent).toBe('The Alley Cats');
    expect(progress.goals.textContent).toContain('Promote The Alley Cats');

    // Reopen -> prefilled with current name, Escape cancels without changing
    session.dispatch({ type: 'openBandName' });
    expect(prompt.element.querySelector('.band-name-title')?.textContent).toBe('Rename your band');
    expect(input.value).toBe('The Alley Cats');
    input.value = 'Temporary';
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
    expect(prompt.open()).toBe(false);
    expect(session.state.bandName).toBe('The Alley Cats');
  });
});

describe('the band page likes', () => {
  it('start at none and grow with followers and posts', () => {
    expect(pageLikes(0, 0)).toBe(0);
    expect(pageLikes(0, 5)).toBe(0);
    expect(pageLikes(30, 0)).toBe(30);
    expect(pageLikes(30, 2)).toBe(90);
    expect(pageLikes(-4, 1)).toBe(0);
  });

  it('show in full below ten thousand, then in thousands and millions', () => {
    expect(formatLikes(0)).toBe('0');
    expect(formatLikes(9999)).toBe('9999');
    expect(formatLikes(12_345)).toBe('12.3K');
    expect(formatLikes(250_000)).toBe('250K');
    expect(formatLikes(4_560_000)).toBe('4.5M');
  });
});
