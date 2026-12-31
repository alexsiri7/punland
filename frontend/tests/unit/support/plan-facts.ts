// A prompt plan compiled from the facts a turn sent, for the turns the backend's tests and evals
// record: they keep a turn's facts, not the game they came from.

import { readdirSync, readFileSync } from 'node:fs';
import { type CharacterSheet, sheetParts } from '../../../src/content/sheets';
import {
  type Act,
  type ActId,
  ANSWER_PREFIX,
  type Character,
  type CharacterId,
  type Content,
  type GameFacts,
  type GameState,
  type GoalId,
  goalTree,
  type HotspotId,
  type InstrumentId,
  type PromptPlan,
  promptPlan,
  type RankingId,
  type RoomId,
  type StatId,
  TOWN_MORNING_MINUTE,
  type WorldId,
} from '../../../src/domain';
import { answers } from '../../../src/rules';

export type Facts = Partial<GameFacts>;

/** The act of facts that name none: no condition is of it. */
const NO_ACT = '(none)';

/**
 * How each fact reaches the plan: `state`, in the game `fromFacts` makes of them; `plan`, read by
 * `planFrom` or `promptPlan` itself; `words`, only by the backend, as it writes the prompt. A new
 * fact fails the typecheck until it is placed here, and in `fromFacts` if a condition reads it.
 */
export const FACTS = {
  carrying: 'state',
  wearing: 'state',
  picked_up: 'state',
  gathered: 'state',
  flags: 'state',
  stats: 'state',
  act: 'state',
  goals: 'state',
  visited: 'state',
  world: 'state',
  shown: 'state',
  known: 'state',
  talked: 'state',
  strangers: 'state',
  band: 'state',
  band_name: 'state',
  songs: 'state',
  rankings: 'state',
  steps: 'state',
  week: 'state',
  day: 'state',
  weekActionsLeft: 'state',
  dayOver: 'state',
  stamps: 'state',
  hint_asks: 'state',
  fired: 'plan',
  spent: 'plan',
  questions: 'plan',
  objectives: 'plan',
  holds: 'plan',
  deals: 'plan',
  plan: 'plan',
  pending: 'words',
  story: 'words',
  met: 'words',
  closed: 'words',
  helps: 'words',
  here: 'words',
  refers: 'words',
  whereabouts: 'words',
  band_feedback: 'words',
  latest_song: 'words',
} satisfies Record<keyof GameFacts, 'state' | 'plan' | 'words'>;

/** The minimal Content, GameState and world matching `facts`. */
export function fromFacts(facts: Facts): { content: Content; state: GameState; world: string | null } {
  const actId = (facts.act ?? NO_ACT) as ActId;
  const world = facts.world ?? null;
  const goalIds = [...new Set([...(facts.goals ?? []), ...(facts.shown ?? [])])];
  const statIds = Object.keys(facts.stats ?? {});
  const band = facts.band ?? [];
  const characters: Record<string, Content['characters'][CharacterId]> = Object.fromEntries(
    band.map((m) => [
      m.character,
      {
        id: m.character as CharacterId,
        name: m.character,
        model: `character/${m.character}`,
        plays: [{ instrument: m.instrument as InstrumentId, skill: m.skill }],
      },
    ]),
  );
  // Each stranger (schema 1.69, `named`): a character with a `stranger` description, its name unheard.
  for (const id of facts.strangers ?? []) {
    characters[id as CharacterId] = { id: id as CharacterId, name: id, model: `character/${id}`, stranger: `someone ${id}` };
  }
  const instruments: Content['instruments'] = Object.fromEntries(
    band.map((m) => [m.instrument, { id: m.instrument as InstrumentId, name: m.instrument }]),
  );
  const rankings: Content['rankings'] = Object.fromEntries(
    Object.entries(facts.rankings ?? {}).map(([id, entries]) => [
      id,
      {
        id: id as RankingId,
        name: id,
        entries: entries.map((entry, i) => ({
          id: entry,
          name: entry,
          score: [{ value: entries.length - i }],
        })),
      },
    ]),
  );
  const roomId = 'room' as RoomId;
  const worldId = (world ?? 'w') as WorldId;
  const hasWeeks = facts.weekActionsLeft !== undefined;
  const weekActions = hasWeeks ? Math.max(1, facts.weekActionsLeft! + 1) : 6;
  const day = facts.day ?? (hasWeeks ? weekActions : undefined);
  const weekStartDay = hasWeeks ? day! - (weekActions - facts.weekActionsLeft!) : undefined;
  const content: Content = {
    worlds: [{ id: worldId, name: worldId, start: roomId }],
    rooms: {
      [roomId]: {
        world: worldId,
        model: 'scene/room',
        label: 'ROOM',
        place: { verb: 'Look', name: 'room' },
        hint: '',
        units: 'scene',
        walkable: [
          { x: 0, y: 0 },
          { x: 1, y: 0 },
          { x: 1, y: 1 },
          { x: 0, y: 1 },
        ],
        start: { x: 0, y: 0 },
        hotspots: [],
      },
    },
    items: {},
    characters,
    watches: [],
    says: [],
    objects: {},
    protagonist: { name: 'Paws', model: 'character/protagonist' },
    start: { room: roomId, items: [] },
    stats: statIds.map((id) => ({ id: id as StatId, name: id, start: 0 })),
    acts: [
      {
        id: actId,
        name: `Act ${actId}`,
        goals: goalIds.map((id) => ({ id: id as GoalId, name: id, hidden: true })),
      },
    ],
    conversations: {},
    questions: [],
    knowledge: {},
    instruments,
    rankings,
    ...(hasWeeks && {
      weeks: {
        actions: weekActions,
        unit: 'days',
        show: { room: roomId, hotspot: 'show' as HotspotId },
        from: { act: actId },
      },
    }),
  };
  const state: GameState = {
    room: roomId,
    at: { x: 0, y: 0 },
    inventory: { carried: [...(facts.carrying ?? [])], pickedUp: [...(facts.picked_up ?? [])] },
    worn: [...(facts.wearing ?? [])],
    journey: { left: {}, gathered: [...(facts.gathered ?? [])] },
    flags: { ...(facts.flags ?? {}) },
    stats: { ...(facts.stats ?? {}) },
    act: actId,
    goals: [...(facts.goals ?? [])],
    addedGoals: [...(facts.shown ?? [])],
    visited: [...(facts.visited ?? [])],
    fired: [],
    known: [...(facts.known ?? [])],
    band: band.map(({ character, instrument }) => ({ character, instrument })),
    ...(facts.band_name !== undefined && { bandName: facts.band_name }),
    placed: {},
    met: Object.fromEntries((facts.talked ?? []).map((id) => [id, { how: 'talked' as const, room: roomId }])),
    song: null,
    songsWritten: facts.songs ?? 0,
    hidden: false,
    back: null,
    selected: null,
    walk: null,
    saying: null,
    cue: null,
    steps: facts.steps ?? 0,
    townMinute: TOWN_MORNING_MINUTE,
    ...(facts.week !== undefined ? { week: facts.week } : hasWeeks ? { week: 1 } : {}),
    ...(day !== undefined && { day }),
    ...(weekStartDay !== undefined && { weekStartDay }),
    ...(facts.dayOver === true && { dayPending: 'end' as const }),
    ...(facts.hint_asks && { hintAsks: facts.hint_asks }),
    ...(facts.stamps && {
      stamps: {
        ...(facts.stamps.flags && { flags: facts.stamps.flags }),
        ...(facts.stamps.talked && { talked: facts.stamps.talked }),
        ...(facts.stamps.shown && { shown: facts.stamps.shown }),
        ...(facts.stamps.stated && { stated: facts.stamps.stated }),
        ...(facts.stamps.stats && { stats: facts.stamps.stats }),
      },
    }),
  };
  return { content, state, world };
}

/** A story's files as they are written: `content/`'s, and each character's sheet by its id. */
export interface StoryFiles {
  acts: { acts: Act[] };
  characters: { characters: Character[] };
  says: { says: Content['says'] };
  sheets: Readonly<Record<string, Omit<CharacterSheet, 'id'>>>;
}

/** The story in `folder`, laid out as `content/` is, with the sheets in `characters/`. */
export function storyFrom(folder: string): StoryFiles {
  const read = (file: string) => JSON.parse(readFileSync(`${folder}/${file}`, 'utf8'));
  return {
    acts: read('acts.json'),
    characters: read('characters.json'),
    says: read('says.json'),
    sheets: Object.fromEntries(
      readdirSync(`${folder}/characters`).map((file) => [file.replace(/\.json$/, ''), read(`characters/${file}`)]),
    ),
  };
}

/** The plan of a turn with `character` that sent `facts`, in the game whose files are `story`. */
export function planFrom(story: StoryFiles, character: string, facts: Facts): PromptPlan {
  const { content, state } = fromFacts(facts);
  const act = story.acts.acts.find(({ id }) => id === facts.act);
  const goals = new Map(act ? goalTree(act).map(({ goal }) => [goal.id as string, goal]) : []);
  const told: Content = {
    ...content,
    says: story.says.says,
    sheets: Object.fromEntries(Object.entries(story.sheets).map(([id, sheet]) => [id, sheetParts(sheet)])),
    characters: Object.fromEntries(
      [...story.characters.characters, ...Object.values(content.characters)].map(({ id }) => {
        const { deals, givesHints } = story.characters.characters.find((c) => c.id === id) ?? {};
        const made = content.characters[id] ?? { id, name: id, model: `character/${id}` };
        return [id, { ...made, ...(deals && { deals }), ...(givesHints && { givesHints }) }];
      }),
    ),
    acts: content.acts.map((made) => ({
      ...made,
      goals: made.goals.map((goal) => {
        const { ask, hints } = goals.get(goal.id) ?? {};
        return { ...goal, ...(ask !== undefined && { ask }), ...(hints && { hints }) };
      }),
    })),
  };
  const sent = { fired: [], spent: [], world: null, ...facts } as unknown as GameFacts;
  const plan = promptPlan(told, state, character, sent, answersFrom(story, character, facts));
  if (!plan) throw new Error(`${character} has no sheet`);
  return plan;
}

/**
 * The knowledge the character can give, by the rules' own `answers`, in a game whose questions and
 * goals are just the open ones and whose knowledge is just what the character could give.
 */
function answersFrom(story: StoryFiles, character: string, facts: Facts): string[] {
  const { content, state } = fromFacts(facts.act === undefined ? {} : { act: facts.act });
  const sheet = story.sheets[character];
  const could = (sheet?.knowledge ?? []).filter(
    ({ id, own, acts, spread }) =>
      !facts.known?.includes(id) &&
      (own || !acts?.length || (acts as string[]).includes(facts.act ?? NO_ACT)) &&
      (!spread || facts.holds?.includes(id)),
  );
  const asking: Content = {
    ...content,
    characters: { [character]: { id: character as CharacterId, name: character, model: '', knows: could.map(({ id }) => id) } },
    questions: sheet?.questions ?? [],
    acts: content.acts.map((act) => ({
      ...act,
      goals: (facts.objectives ?? []).map(({ id, name }) => ({ id: id as GoalId, name })),
    })),
    knowledge: Object.fromEntries(could.map(({ id, answers: to, fact, line }) => [id, { id, answers: to, fact, line }])),
  };
  const asked = { ...state, asked: [...(facts.questions ?? [])] };
  return answers(asking, asked, character).map(({ id }) => id.slice(ANSWER_PREFIX.length));
}
