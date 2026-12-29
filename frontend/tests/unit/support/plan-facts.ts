import {
  type Act,
  type ActId,
  ANSWER_PREFIX,
  type Brief,
  type Character,
  type CharacterId,
  type Condition,
  type Content,
  conditionId,
  type Deal,
  type FlagValue,
  type GameState,
  type Goal,
  type GoalId,
  type HotspotId,
  type InstrumentId,
  type Knowledge,
  type KnowledgeId,
  type PromptPlan,
  promptPlan,
  type Question,
  type QuestionId,
  type RankingId,
  type RoomId,
  type Says,
  SHEET_CONDITION_LISTS,
  type SheetConditionList,
  type SheetConditions,
  type Stamp,
  type StatId,
  TOWN_MORNING_MINUTE,
  type WorldId,
  allHold,
  firedKey,
} from '../../../src/domain';
import { answers, toldKnowledge } from '../../../src/rules';

const NODE_FS = 'node:fs';
const NODE_PATH = 'node:path';

const fs: {
  existsSync(path: string): boolean;
  readdirSync(path: string): string[];
  readFileSync(path: string, encoding: 'utf8'): string;
} = await import(/* @vite-ignore */ NODE_FS);
const path: {
  join(...parts: string[]): string;
} = await import(/* @vite-ignore */ NODE_PATH);

export interface RawObjective {
  id: string;
  name: string;
  ask?: string;
  under?: string;
}

export interface RawDealFact {
  id: string;
  state: 'hidden' | 'unrevealed' | 'stated' | 'ready' | 'done';
  can_give?: boolean;
  lapsed?: boolean;
  not_yet?: string;
}

export interface RawFacts {
  carrying?: string[];
  wearing?: string[];
  picked_up?: string[];
  gathered?: string[];
  flags?: Record<string, FlagValue>;
  stats?: Record<string, number>;
  act?: string | null;
  goals?: string[];
  shown?: string[];
  visited?: string[];
  world?: string | null;
  fired?: string[];
  spent?: string[] | null;
  pending?: string[] | null;
  known?: string[];
  talked?: string[];
  met?: string[] | null;
  strangers?: string[];
  questions?: string[];
  closed?: string[];
  objectives?: RawObjective[];
  helps?: string[];
  here?: string[];
  holds?: string[];
  refers?: { knowledge: string; to: string }[];
  band?: { character: string; instrument: string; skill: number }[];
  band_name?: string | null;
  songs?: number;
  rankings?: Record<string, string[]>;
  steps?: number;
  week?: number;
  day?: number;
  weekActionsLeft?: number | null;
  dayOver?: boolean;
  stamps?: {
    flags?: Record<string, Stamp>;
    talked?: Record<string, Stamp>;
    shown?: Record<string, Stamp>;
    stated?: Record<string, Stamp>;
    stats?: Record<string, Stamp>;
  };
  deals?: Record<string, RawDealFact[]>;
  hint_asks?: Record<string, number>;
}

interface RawSheetKnowledge {
  id: string;
  answers?: string[];
  fact: string;
  line: string;
  own?: boolean;
  acts?: string[];
  spread?: boolean;
}

interface RawSheetQuestion {
  id: string;
  text: string;
}

interface RawSheet {
  name?: string;
  givesHints?: boolean;
  situation?: { when?: Condition[] }[];
  knowsText?: { when?: Condition[] }[];
  mustNotReveal?: { when?: Condition[] }[];
  must_say?: { when?: Condition[] }[];
  goals?: { when?: Condition[] }[];
  brief?: { when?: Condition[] }[];
  knowledge?: RawSheetKnowledge[];
  questions?: RawSheetQuestion[];
}

interface RawCharacterEntry {
  id: string;
  name?: string;
  stranger?: string;
  givesHints?: boolean;
  triggers?: Character['triggers'];
  deals?: Deal[];
  plays?: Character['plays'];
}

interface RawAct {
  id: string;
  name?: string;
  goals?: Goal[];
  next?: { act: string; when?: Condition[] }[];
}

interface LoadedStory {
  acts: RawAct[];
  characters: Record<string, RawCharacterEntry>;
  says: Says[];
  sheets: Record<string, RawSheet>;
  sheetConditions: Record<string, SheetConditions>;
}

const storyCache = new Map<string, LoadedStory>();

function readJson<T>(filePath: string): T {
  return JSON.parse(fs.readFileSync(filePath, 'utf8')) as T;
}

function loadStory(storyDir: string): LoadedStory {
  const cached = storyCache.get(storyDir);
  if (cached) return cached;

  const actsData = readJson<{ acts?: RawAct[] }>(path.join(storyDir, 'acts.json'));
  const charsData = readJson<{ characters?: RawCharacterEntry[] }>(path.join(storyDir, 'characters.json'));
  const saysPath = path.join(storyDir, 'says.json');
  const saysData = fs.existsSync(saysPath) ? readJson<{ says?: Says[] }>(saysPath) : { says: [] };

  const characters: Record<string, RawCharacterEntry> = {};
  for (const c of charsData.characters ?? []) characters[c.id] = c;

  const sheets: Record<string, RawSheet> = {};
  const sheetConditions: Record<string, SheetConditions> = {};
  const charsDir = path.join(storyDir, 'characters');
  if (fs.existsSync(charsDir)) {
    for (const file of fs.readdirSync(charsDir).sort()) {
      if (!file.endsWith('.json')) continue;
      const id = file.slice(0, -5);
      const sheet = readJson<RawSheet>(path.join(charsDir, file));
      sheets[id] = sheet;
      const conds: Partial<Record<SheetConditionList, readonly (readonly Condition[])[]>> = {};
      let any = false;
      for (const list of SHEET_CONDITION_LISTS) {
        const whens = (sheet[list] ?? [])
          .map((e) => e.when ?? [])
          .filter((w) => w.length > 0);
        if (whens.length > 0) {
          conds[list] = whens;
          any = true;
        }
      }
      if (any) sheetConditions[id] = conds;
    }
  }

  const loaded: LoadedStory = {
    acts: actsData.acts ?? [],
    characters,
    says: saysData.says ?? [],
    sheets,
    sheetConditions,
  };
  storyCache.set(storyDir, loaded);
  return loaded;
}

function flattenGoalsHidden(goals: readonly Goal[] | undefined): Goal[] {
  const out: Goal[] = [];
  for (const g of goals ?? []) {
    const { goals: children, ...rest } = g;
    out.push({ ...rest, hidden: true });
    if (children?.length) out.push(...flattenGoalsHidden(children));
  }
  return out;
}

function firstHoldingNotYet(
  content: Content,
  state: GameState,
  world: string | null,
  entries: readonly Brief[] | undefined,
): Brief | undefined {
  for (const entry of entries ?? []) {
    if (allHold(content, state, entry.when, world)) return entry;
  }
  return undefined;
}

/**
 * Computes `{ plan, not_yet }` for a hand-written `GameFacts` record against a story content folder
 * (`<storyDir>/{acts.json,characters.json,says.json,characters/*.json}`), using the real engine.
 */
export function planForFacts(
  storyDir: string,
  character: string | undefined,
  facts: RawFacts,
): { plan: PromptPlan; not_yet: Record<string, string> } {
  const story = loadStory(storyDir);
  const actId = (facts.act ?? '') as ActId;
  const world = facts.world ?? null;
  const roomId = '__room__' as RoomId;
  const worldId = (world ?? '__none__') as WorldId;

  // Build acts with flattened hidden goals so `shown` matches `facts.shown` exactly.
  const shownSet = new Set(facts.shown ?? []);
  const goalSet = new Set(facts.goals ?? []);
  const objectiveIds = new Set((facts.objectives ?? []).map((o) => o.id));
  const acts: Act[] = story.acts.map((a) => {
    const flat = flattenGoalsHidden(a.goals);
    const seen = new Set(flat.map((g) => g.id));
    if (a.id === actId) {
      for (const id of [...shownSet, ...goalSet, ...objectiveIds]) {
        if (!seen.has(id as GoalId)) {
          seen.add(id as GoalId);
          flat.push({ id: id as GoalId, name: id, hidden: true });
        }
      }
    }
    return {
      id: a.id as ActId,
      name: a.name ?? a.id,
      goals: flat,
      ...(a.next && {
        next: a.next.map((n) => ({ act: n.act as ActId, ...(n.when && { when: n.when }) })),
      }),
    };
  });
  if (actId && !acts.some((a) => a.id === actId)) {
    const extraGoals = [...new Set([...shownSet, ...goalSet, ...objectiveIds])].map(
      (id): Goal => ({ id: id as GoalId, name: id, hidden: true }),
    );
    acts.push({ id: actId, name: actId, goals: extraGoals });
  }

  // Stats: plain stored stats so `statValue` returns `facts.stats` directly without recomputing `sumOf`.
  const stats = Object.keys(facts.stats ?? {}).map((id) => ({
    id: id as StatId,
    name: id,
    start: 0,
  }));

  // Rankings: constant descending scores so `placeOf` returns the exact 1-based place from `facts.rankings`.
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

  // Band instruments & plays.
  const band = facts.band ?? [];
  const instruments: Record<string, Content['instruments'][string]> = {};
  const bandPlays = new Map<string, { instrument: InstrumentId; skill: number }[]>();
  for (const m of band) {
    instruments[m.instrument] = { id: m.instrument as InstrumentId, name: m.instrument };
    const list = bandPlays.get(m.character) ?? [];
    list.push({ instrument: m.instrument as InstrumentId, skill: m.skill });
    bandPlays.set(m.character, list);
  }

  // Characters: strangers follow `facts.strangers`, band skills follow `facts.band`, deals follow
  // `facts.deals` (for hint ladders) while keeping `notYet` intact.
  const strangersSet = new Set(facts.strangers ?? []);
  const dealsByOwner = facts.deals ?? {};
  const characters: Record<string, Character> = {};
  const allCharIds = new Set([
    ...Object.keys(story.characters),
    ...Object.keys(story.sheets),
    ...strangersSet,
    ...band.map((m) => m.character),
    ...Object.keys(dealsByOwner),
  ]);

  const synthesizedStated: string[] = [];
  const synthesizedFired: string[] = [...(facts.fired ?? []), ...(facts.spent ?? [])];

  for (const cid of allCharIds) {
    const raw = story.characters[cid];
    const sheet = story.sheets[cid];
    const isStranger = strangersSet.has(cid);
    const plays = bandPlays.get(cid) ?? raw?.plays;
    const rawDeals = raw?.deals ?? [];
    const factDeals = new Map((dealsByOwner[cid] ?? []).map((d) => [d.id, d]));

    // Adjust each deal's gate so `dealState` in `unlockedHints` matches `facts.deals[cid]`.
    const adjustedDeals: Deal[] = rawDeals.map((deal) => {
      const df = factDeals.get(deal.id);
      if (!df) return deal;
      const key = firedKey(cid, deal.id);
      if (df.state === 'stated' || df.state === 'ready') {
        synthesizedStated.push(key);
        return {
          ...deal,
          when: [],
          requires: df.state === 'ready' ? [] : [{ flag: '__never_ready__' }],
          ...(deal.show && { show: [] }),
        };
      }
      if (df.state === 'done') {
        synthesizedFired.push(key);
        return deal;
      }
      return { ...deal, when: [{ flag: '__never_active__' }] };
    });

    characters[cid] = {
      id: cid as CharacterId,
      name: raw?.name ?? sheet?.name ?? cid,
      model: `character/${cid}`,
      ...(isStranger && { stranger: raw?.stranger ?? `someone ${cid}` }),
      ...((raw?.givesHints === true || sheet?.givesHints === true) && { givesHints: true as const }),
      ...(raw?.triggers && { triggers: raw.triggers }),
      ...(adjustedDeals.length > 0 && { deals: adjustedDeals }),
      ...(plays && { plays }),
    };
  }

  // Knowledge and questions from the character's sheet (if character is given).
  const knowledge: Record<string, Knowledge> = {};
  const questions: Question[] = [];
  const holdsSet = new Set(facts.holds ?? []);
  const sheet = character ? story.sheets[character] : undefined;
  if (character && sheet) {
    const ownKnows: KnowledgeId[] = [];
    for (const q of sheet.questions ?? []) {
      questions.push({ id: q.id as QuestionId, text: q.text });
    }
    for (const k of sheet.knowledge ?? []) {
      const kid = k.id as KnowledgeId;
      const isSpread = k.spread === true;
      const isOwn = k.own === true;
      if (isOwn || (isSpread && holdsSet.has(k.id))) {
        ownKnows.push(kid);
      }
      knowledge[k.id] = {
        id: kid,
        answers: (k.answers ?? []) as (QuestionId | GoalId)[],
        fact: k.fact,
        line: k.line,
        ...(!isOwn && !isSpread && { common: true, ...(k.acts?.length && { acts: k.acts as ActId[] }) }),
        ...(isSpread && {
          spread: {
            among: [character as CharacterId],
            holders: holdsSet.has(k.id) ? 1 : 0,
          },
        }),
      };
    }
    if (characters[character]) {
      characters[character] = { ...characters[character]!, knows: ownKnows };
    }
  }

  const hasWeeks = facts.weekActionsLeft !== undefined && facts.weekActionsLeft !== null;
  const weekActions = hasWeeks ? Math.max(1, facts.weekActionsLeft! + 1) : 6;
  const day = facts.day ?? (hasWeeks ? weekActions : undefined);
  const weekStartDay = hasWeeks ? day! - (weekActions - facts.weekActionsLeft!) : undefined;

  const content: Content = {
    worlds: [{ id: worldId, name: worldId, start: roomId }],
    rooms:
      world !== null
        ? {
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
          }
        : {},
    items: {},
    characters,
    watches: [],
    says: story.says,
    objects: {},
    protagonist: { name: 'Paws', model: 'character/protagonist' },
    start: { room: roomId, items: [] },
    stats,
    acts,
    conversations: {},
    questions,
    knowledge,
    instruments,
    rankings,
    sheets: story.sheetConditions,
    ...(hasWeeks && {
      weeks: {
        actions: weekActions,
        unit: 'days',
        show: { room: roomId, hotspot: 'show' as HotspotId },
        from: { act: actId },
      },
    }),
  };

  // Reached goals not in `facts.shown` must not make `{ shown: g }` true, while `shown` goals
  // are in `addedGoals`. `facts.goals` goes into `state.goals`.
  const state: GameState = {
    room: world !== null ? roomId : '__missing__',
    at: { x: 0, y: 0 },
    inventory: {
      carried: [...(facts.carrying ?? [])],
      pickedUp: [...(facts.picked_up ?? [])],
    },
    worn: [...(facts.wearing ?? [])],
    journey: { left: {}, gathered: [...(facts.gathered ?? [])] },
    flags: { ...(facts.flags ?? {}) },
    stats: { ...(facts.stats ?? {}) },
    act: actId,
    goals: [...(facts.goals ?? [])],
    addedGoals: [...new Set([...(facts.shown ?? []), ...(facts.objectives ?? []).map((o) => o.id)])],
    visited: [...(facts.visited ?? [])],
    fired: [...new Set(synthesizedFired)],
    ...(synthesizedStated.length > 0 && { stated: [...new Set(synthesizedStated)] }),
    known: [...(facts.known ?? [])],
    asked: [...(facts.questions ?? [])],
    band: band.map(({ character: c, instrument }) => ({ character: c, instrument })),
    ...(facts.band_name !== undefined && facts.band_name !== null && { bandName: facts.band_name }),
    placed: {},
    met: Object.fromEntries(
      (facts.talked ?? []).map((id) => [id, { how: 'talked' as const, room: roomId }]),
    ),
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
    ...(facts.stamps && {
      stamps: {
        ...(facts.stamps.flags && { flags: facts.stamps.flags }),
        ...(facts.stamps.talked && { talked: facts.stamps.talked }),
        ...(facts.stamps.shown && { shown: facts.stamps.shown }),
        ...(facts.stamps.stated && { stated: facts.stamps.stated }),
        ...(facts.stamps.stats && { stats: facts.stamps.stats }),
      },
    }),
    ...(facts.hint_asks && { hintAsks: { ...facts.hint_asks } }),
  };

  // Compute `answers` against the exact open questions and open objectives stated in `facts`.
  let planAnswers: string[] | undefined;
  let planTold: string[] | undefined;
  if (character !== undefined) {
    const sheetQuestionIds = new Set(questions.map((q) => q.id as string));
    const answerObjectives = (facts.objectives ?? []).filter((o) => !sheetQuestionIds.has(o.id));
    const answerContent: Content = {
      ...content,
      knowledge: Object.fromEntries(
        Object.entries(content.knowledge).map(([id, k]) =>
          k.spread && !holdsSet.has(id)
            ? [id, { id: k.id, answers: k.answers, fact: k.fact, line: k.line }]
            : [id, k],
        ),
      ),
      acts: [
        {
          id: actId,
          name: actId,
          goals: answerObjectives.map((o) => ({ id: o.id as GoalId, name: o.name })),
        },
      ],
    };
    const answerState: GameState = {
      ...state,
      goals: [],
      addedGoals: [],
    };
    planAnswers = answers(answerContent, answerState, character).map((t) =>
      t.id.slice(ANSWER_PREFIX.length),
    );
    planTold = toldKnowledge(content, state, character);
  }

  // Hand-written facts list spent triggers directly in `facts.fired` / `facts.spent`, so clear
  // act transitions and trigger `onFire` goals so `settled()` does not mark extra triggers spent.
  const evalContent: Content = {
    ...content,
    acts: content.acts.map(({ next: _, ...rest }) => rest),
    characters: {
      ...content.characters,
      ...(character &&
        content.characters[character] && {
          [character]: {
            ...content.characters[character]!,
            triggers: (content.characters[character]!.triggers ?? []).map((t) => ({
              ...t,
              onFire: [{ effects: [] }],
            })),
          },
        }),
    },
  };

  const plan = promptPlan(evalContent, state, character, {
    ...(planAnswers !== undefined && { answers: planAnswers }),
    ...(planTold !== undefined && { told: planTold }),
  });

  // Compute deal `not_yet` condition ids for the character's stated deals.
  const not_yet: Record<string, string> = {};
  if (character !== undefined) {
    const rawDeals = story.characters[character]?.deals ?? [];
    const dealById = new Map(rawDeals.map((d) => [d.id, d]));
    for (const df of dealsByOwner[character] ?? []) {
      if (df.state !== 'stated') continue;
      const deal = dealById.get(df.id);
      if (!deal?.notYet?.length) continue;
      const hit = firstHoldingNotYet(content, state, world, deal.notYet);
      if (hit !== undefined) not_yet[df.id] = conditionId(hit.when ?? []);
    }
  }

  return { plan, not_yet };
}
