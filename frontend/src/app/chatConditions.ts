import { type CharacterId, type ChatGift, CHOICE_TOKEN, type Condition, type Content, type Effect, type FlagValue, goalTree, holds, type GameState } from '../domain';
import type { Picked, Picker } from '../presentation/ui';

/**
 * The conditions Edit chat sets on an option (scenes spec, "Fixing a chat", Alex 2026-12-22), put
 * in words, and what an option or the story gives. Nearly all can be picked; one that can't (a score
 * measured against another) is told in words and kept as it is.
 */

/** The conditions about one thing, each with how it reads when it holds and when it is turned round. */
const KINDS = [
  { key: 'has', is: 'he has', not: 'he doesn’t have' },
  { key: 'known', is: 'he knows that', not: 'he doesn’t know yet that' },
  { key: 'goal', is: 'the goal is done:', not: 'the goal isn’t done yet:' },
  { key: 'shown', is: 'the goal is on his list or done:', not: 'the goal isn’t on his list yet:' },
  { key: 'act', is: 'it is', not: 'it isn’t' },
  { key: 'talked', is: 'he has talked to', not: 'he hasn’t talked yet to' },
  { key: 'named', is: 'he knows the name of', not: 'he doesn’t know the name of' },
  { key: 'inBand', is: 'in his band:', not: 'not in his band:' },
  { key: 'visited', is: 'he has been to', not: 'he hasn’t been to' },
  { key: 'world', is: 'he is in the world', not: 'he isn’t in the world' },
  { key: 'wearing', is: 'he is wearing', not: 'he isn’t wearing' },
  { key: 'pickedUp', is: 'he has picked up at some point', not: 'he has never picked up' },
  { key: 'flag', is: 'the story flag is set:', not: 'the story flag isn’t set:' },
] as const;

const short = (text: string): string => (text.length > 80 ? `${text.slice(0, 77).trimEnd()}…` : text);

/** Reads every object in `value`, the lists' ones too. */
function eachObject(value: unknown, visit: (held: Record<string, unknown>) => void): void {
  if (typeof value !== 'object' || value === null) return;
  if (!Array.isArray(value)) visit(value as Record<string, unknown>);
  for (const held of Object.values(value)) eachObject(held, visit);
}

type Thing = { readonly id: string; readonly name: string };

/** A flag that holds a value other than true goes by both, "act3-lead=husk". */
const flagThing = (flag: string, value: unknown = true): string => (value === true ? flag : `${flag}=${JSON.stringify(value)}`);
const flagOf = (thing: string): { flag: string; value: FlagValue } => {
  const at = thing.indexOf('=');
  return at < 0 ? { flag: thing, value: true } : { flag: thing.slice(0, at), value: JSON.parse(thing.slice(at + 1)) as FlagValue };
};

/** What the content says about flags and times, in order of name: what it tests or sets. */
function usedBy(content: Content): { flags: string[]; since: string[] } {
  const flags = new Set<string>();
  const since = new Set<string>();
  eachObject(content, (held) => {
    if (typeof held.flag === 'string') flags.add(flagThing(held.flag, held.is));
    if (typeof held.set === 'string') flags.add(flagThing(held.set, held.to));
    if (typeof held.ago === 'object' && held.ago !== null) since.add(JSON.stringify(held.ago));
  });
  return { flags: [...flags].sort(), since: [...since].sort() };
}

type Key = (typeof KINDS)[number]['key'];

/** What a condition of each kind can be about, by id, with the name it goes by. */
function thingsOf(content: Content) {
  const byName = (list: Thing[]) => list.sort((a, b) => a.name.localeCompare(b.name));
  const items = byName(Object.entries(content.items).map(([id, { name }]) => ({ id, name })));
  const characters = byName(Object.values(content.characters).map(({ id, name }) => ({ id, name })));
  const goals = content.acts.flatMap((act) => goalTree(act).map(({ goal }) => ({ id: goal.id as string, name: `${goal.name} (${act.name})` })));
  const { flags, since } = usedBy(content);
  const nameIn = (list: readonly Thing[], id: string) => list.find((t) => t.id === id)?.name ?? id;
  const about: Record<Key, readonly Thing[]> = {
    has: items,
    known: byName(Object.values(content.knowledge).map(({ id, fact }) => ({ id, name: short(fact) }))),
    goal: goals,
    shown: goals,
    act: content.acts.map(({ id, name }) => ({ id, name: content.acts.filter((a) => a.name === name).length > 1 ? `${name} (${id})` : name })),
    talked: characters,
    named: characters,
    inBand: characters.filter(({ id }) => (content.characters[id as CharacterId]?.plays?.length ?? 0) > 0),
    visited: byName(Object.entries(content.rooms).map(([id, { place }]) => ({ id, name: place.name }))),
    world: Object.values(content.worlds).map(({ id, name }) => ({ id, name })),
    wearing: items,
    pickedUp: items,
    flag: flags.map((id) => {
      const { flag, value } = flagOf(id);
      return { id, name: value === true ? flag : `${flag} is ${String(value)}` };
    }),
  };
  return {
    ...about,
    stats: content.stats.map(({ id, name }): Thing => ({ id, name })),
    instruments: Object.values(content.instruments).map(({ id, name }): Thing => ({ id, name })),
    places: Object.values(content.rankings).flatMap((ranking) =>
      ranking.entries.map((entry): Thing => ({ id: JSON.stringify([ranking.id, entry.id]), name: `${entry.player ? content.protagonist.name : entry.name} on ${ranking.name}` })),
    ),
    since: since.map((id): Thing => {
      const ago = JSON.parse(id) as { flag?: string; talked?: string; shown?: string };
      const name = ago.flag !== undefined ? `the story flag ${ago.flag} was set` : ago.talked !== undefined ? `he talked to ${nameIn(characters, ago.talked)}` : `the goal ${nameIn(goals, ago.shown!)} came up`;
      return { id, name };
    }),
  };
}

/** The counts a condition can put a limit to, each with how it reads. */
const COUNTS = [
  { key: 'bandSize', name: 'band members' },
  { key: 'songs', name: 'songs written' },
  { key: 'week', name: 'the week' },
  { key: 'day', name: 'the day' },
] as const;

/** The conditions with nothing to pick: each holds or not. */
const PLAIN = [
  { key: 'bandNamed', is: 'the band has a name', not: 'the band has no name yet' },
  { key: 'showNight', is: 'it is show night', not: 'it isn’t show night' },
  { key: 'dayOver', is: 'the day’s action is taken', not: 'the day’s action isn’t taken yet' },
] as const;

const AGO = [
  { of: undefined, name: 'story steps' },
  { of: 'day', name: 'days' },
  { of: 'week', name: 'weeks' },
] as const;

const keysAre = (value: object, ...keys: string[]) => Object.keys(value).length === keys.length && keys.every((key) => key in value);

export function conditionPicker(content: Content, state: GameState): Picker<Condition> {
  const things = thingsOf(content);
  /** Each kind the right way round; every one of them can be turned round. */
  const kinds: (Picker<Condition>['kinds'][number] & { readonly not: string })[] = [
    ...KINDS.map(({ key, is, not }) => ({ id: key, label: is, not, things: things[key] })),
    { id: 'stat', label: 'his score is at least:', not: 'his score is less than:', things: things.stats, number: { label: 'How much' } },
    ...COUNTS.flatMap(({ key, name }) => [
      { id: `${key}:atLeast`, label: `${name}: at least`, not: `${name}: fewer than`, number: { label: 'How many' } },
      { id: `${key}:atMost`, label: `${name}: at most`, not: `${name}: more than`, number: { label: 'How many' } },
    ]),
    { id: 'bandHas', label: 'someone in the band plays', not: 'nobody in the band plays', things: things.instruments, number: { label: 'At this skill or better (empty: any)', optional: true } },
    { id: 'rank', label: 'in the top places of a chart:', not: 'not in the top places of a chart:', things: things.places, number: { label: 'This place or better' } },
    ...AGO.map(({ of, name }) => ({ id: `ago:${of ?? 'steps'}`, label: `this many ${name} have passed since`, not: `fewer ${name} have passed since`, things: things.since, number: { label: `How many ${name}` } })),
    ...PLAIN.map(({ key, is, not }) => ({ id: key, label: is, not })),
    { id: 'any', label: 'one of these is true:', not: 'none of these is true:', nested: true as const },
  ];
  /** The kind and what is picked for a condition the right way round; null for one that can't be picked. */
  const straight = (c: Condition): Picked<Condition> | null => {
    if ('any' in c) return { kind: 'any', nested: c.any };
    if ('flag' in c) return { kind: 'flag', thing: flagThing(c.flag, c.is) };
    if ('stat' in c) return typeof c.atLeast === 'number' ? { kind: 'stat', thing: c.stat, number: c.atLeast } : null;
    if ('bandHas' in c) return { kind: 'bandHas', thing: c.bandHas, ...(c.skill !== undefined && { number: c.skill }) };
    if ('rank' in c) return { kind: 'rank', thing: JSON.stringify([c.rank, c.entry]), number: c.atMost };
    if ('ago' in c) return AGO.some(({ of }) => of === c.of) ? { kind: `ago:${c.of ?? 'steps'}`, thing: JSON.stringify(c.ago), number: c.steps } : null;
    for (const { key } of COUNTS) {
      const range = (c as Record<string, unknown>)[key] as { atLeast?: number; atMost?: number } | undefined;
      if (!range) continue;
      if (keysAre(range, 'atLeast')) return { kind: `${key}:atLeast`, number: range.atLeast! };
      return keysAre(range, 'atMost') ? { kind: `${key}:atMost`, number: range.atMost! } : null;
    }
    for (const { key } of PLAIN) if (key in c) return { kind: key };
    const kind = KINDS.find(({ key }) => keysAre(c, key));
    return kind ? { kind: kind.key, thing: (c as Record<string, unknown>)[kind.key] as string } : null;
  };
  const read = (condition: Condition): Picked<Condition> | null => {
    if (!('not' in condition)) return straight(condition);
    const inner = straight(condition.not);
    return inner && { ...inner, kind: `not:${inner.kind}` };
  };
  const makeStraight = ({ kind, thing = '', number, nested = [] }: Picked<Condition>): Condition => {
    const made = (): unknown => {
      if (kind === 'any') return { any: nested };
      if (kind === 'flag') {
        const { flag, value } = flagOf(thing);
        return { flag, ...(value !== true && { is: value }) };
      }
      if (kind === 'stat') return { stat: thing, atLeast: number };
      if (kind === 'bandHas') return { bandHas: thing, ...(number !== undefined && { skill: number }) };
      if (kind === 'rank') {
        const [rank, entry] = JSON.parse(thing) as [string, string];
        return { rank, entry, atMost: number };
      }
      const [key, way] = kind.split(':');
      if (key === 'ago') return { ago: JSON.parse(thing) as unknown, steps: number, ...(way !== 'steps' && { of: way }) };
      if (way !== undefined) return { [key!]: { [way]: number } };
      return { [kind]: PLAIN.some((p) => p.key === kind) ? true : thing };
    };
    return made() as Condition;
  };
  const describe = (condition: Condition): string => {
    const pick = read(condition);
    if (pick) {
      const id = pick.kind.replace(/^not:/, '');
      const kind = kinds.find((k) => k.id === id)!;
      if (id === 'any') return pick.kind === id ? pick.nested!.map(describe).join(', or ') : `none of: ${pick.nested!.map(describe).join('; ')}`;
      const words = [
        pick.kind === id ? kind.label : kind.not,
        kind.things?.find((t) => t.id === pick.thing)?.name ?? pick.thing,
        pick.number !== undefined && (id === 'bandHas' ? `at ${pick.number} or better` : id === 'rank' || id.startsWith('ago:') ? `(${pick.number})` : String(pick.number)),
      ];
      return words.filter(Boolean).join(' ');
    }
    if ('not' in condition) return `not (${describe(condition.not)})`;
    for (const { key, name } of COUNTS) {
      const range = (condition as Record<string, unknown>)[key] as { atLeast?: number; atMost?: number } | undefined;
      if (range) return `${name}: ${[range.atLeast !== undefined && `at least ${range.atLeast}`, range.atMost !== undefined && `at most ${range.atMost}`].filter(Boolean).join(', ')}`;
    }
    const stat = (id: string) => things.stats.find((s) => s.id === id)?.name ?? id;
    if ('stat' in condition && typeof condition.atLeast === 'object') return `${stat(condition.stat)} is at least ${stat(condition.atLeast.stat)}${condition.atLeast.plus ? ` plus ${condition.atLeast.plus}` : ''}`;
    if ('ran' in condition) return `he has just run across ${things.visited.find(({ id }) => id === condition.ran)?.name ?? condition.ran}`;
    if ('gathered' in condition) return `the dream has ${condition.gathered}`;
    if ('highest' in condition) return `${stat(condition.highest)} is the highest of ${condition.among.map(stat).join(', ')}`;
    return JSON.stringify(condition);
  };
  return {
    kinds: kinds.flatMap(({ not, ...kind }) => [kind, { ...kind, id: `not:${kind.id}`, label: not }]),
    read,
    make: (pick) => {
      const straightened = makeStraight({ ...pick, kind: pick.kind.replace(/^not:/, '') });
      return pick.kind.startsWith('not:') ? { not: straightened } : straightened;
    },
    describe,
    holds: (condition) => holds(content, state, condition),
  };
}

/** The places on the map a flag shows, by that flag (one shown by having been there can't be given). */
function placesOf(content: Content): { id: string; name: string }[] {
  const rooms = new Set(Object.values(content.worlds).flatMap((world) => ('map' in world && typeof world.map === 'string' ? [world.map] : [])));
  return [...rooms, 'map'].flatMap((room) => (Object.hasOwn(content.rooms, room) ? content.rooms[room]!.hotspots : [])).flatMap((hotspot) => {
    const shown = hotspot.presentWhen?.length === 1 ? hotspot.presentWhen[0]! : undefined;
    return shown && 'flag' in shown && (shown.is ?? true) === true && hotspot.name !== undefined ? [{ id: shown.flag, name: hotspot.name }] : [];
  });
}

/** What a written option can give (`written`), or also what the story can (`story`), and how it reads. */
export function giftPicker(content: Content): { written: Picker<ChatGift>; story: Picker<Effect>; changes(effect: Effect): boolean } {
  const things = thingsOf(content);
  const places = placesOf(content);
  const hidden = new Set<string>(content.acts.flatMap((act) => goalTree(act).filter(({ goal, above }) => goal.hidden || above.some((g) => g.hidden)).map(({ goal }) => goal.id)));
  const written: Picker<ChatGift>['kinds'] = [
    { id: 'give', label: 'Gives the item', things: things.has },
    { id: 'addGoal', label: 'Adds the objective', things: things.goal.filter(({ id }) => hidden.has(id)) },
    { id: 'reachGoal', label: 'Completes the objective', things: things.goal },
    { id: 'place', label: 'Puts on the map', things: places },
    { id: 'learn', label: 'Tells him that', things: things.known },
    { id: 'set', label: 'Sets the story flag', things: things.flag },
  ];
  const parts = Object.values(content.characters).flatMap(({ id, name, plays = [] }) =>
    plays.map(({ instrument }) => ({ id: JSON.stringify([id, instrument]), name: `${name} on ${content.instruments[instrument]?.name ?? instrument}` })),
  );
  const story: Picker<Effect>['kinds'] = [
    ...written,
    { id: 'pickUp', label: 'He picks up', things: things.has },
    { id: 'take', label: 'Takes the item from him', things: things.has },
    { id: 'wear', label: 'He puts on', things: things.has },
    { id: 'takeOff', label: 'He takes off', things: things.has },
    { id: 'changeStat', label: 'Adds to his score', things: things.stats, number: { label: 'How much (less than 0 takes it away)', any: true } },
    { id: 'join', label: 'Joins the band:', things: parts },
    { id: 'leave', label: 'Leaves the band:', things: things.inBand },
    { id: 'ask', label: 'Opens the question', things: content.questions.map(({ id, text }) => ({ id, name: text })) },
    { id: 'goTo', label: 'Takes him to', things: things.visited },
    { id: 'enterWorld', label: 'Takes him into the world', things: things.world },
    { id: 'goBack', label: 'Takes him back to where he was' },
    { id: 'startDay', label: 'Starts the first day' },
    { id: 'endDay', label: 'Ends the day' },
    { id: 'nameBand', label: 'Asks him to name the band' },
    { id: 'closeChat', label: 'Closes the conversation' },
  ];
  /** Those with nothing to pick, `{ endDay: true }`. */
  const plain = new Set(story.filter((kind) => !kind.things).map(({ id }) => id));
  const read = (effect: Effect): Picked<Effect> | null => {
    if ('set' in effect) return { kind: effect.to === true && places.some(({ id }) => id === effect.set) ? 'place' : 'set', thing: flagThing(effect.set, effect.to) };
    if ('changeStat' in effect) return typeof effect.by === 'number' ? { kind: 'changeStat', thing: effect.changeStat, number: effect.by } : null;
    if ('join' in effect) return effect.as === CHOICE_TOKEN ? null : { kind: 'join', thing: JSON.stringify([effect.join, effect.as]) };
    const kind = story.find(({ id }) => keysAre(effect, id))?.id;
    if (kind === undefined) return null;
    return plain.has(kind) ? { kind } : { kind, thing: (effect as unknown as Record<string, string>)[kind]! };
  };
  const make = ({ kind, thing = '', number }: Picked<Effect>): Effect => {
    if (kind === 'place' || kind === 'set') {
      const { flag, value } = flagOf(thing);
      return { set: flag, to: value };
    }
    if (kind === 'changeStat') return { changeStat: thing, by: number } as unknown as Effect;
    if (kind === 'join') {
      const [join, as] = JSON.parse(thing) as [string, string];
      return { join, as } as unknown as Effect;
    }
    return { [kind]: plain.has(kind) ? true : thing } as unknown as Effect;
  };
  const describe = (effect: Effect): string => {
    const pick = read(effect);
    if (pick) {
      const kind = story.find(({ id }) => id === pick.kind)!;
      const name = kind.things?.find(({ id }) => id === pick.thing)?.name ?? things.goal.find(({ id }) => id === pick.thing)?.name ?? pick.thing;
      return [kind.label, name, pick.number].filter((word) => word !== undefined).join(' ');
    }
    const of = (list: readonly Thing[], id: string) => list.find((t) => t.id === id)?.name ?? id;
    if ('join' in effect) return `${of(things.named, effect.join)} joins the band, on what he picks`;
    if ('changeStat' in effect) return `Adds to ${of(things.stats, effect.changeStat)}, worked out from another score`;
    if ('goTo' in effect) return `Takes him to ${of(things.visited, effect.goTo)}`;
    if ('prompt' in effect) return `Asks him “${effect.prompt}”: ${effect.options.map(({ text }) => text).join(' / ')}`;
    if ('connect' in effect) return 'Opens the string board';
    if ('compose' in effect) return 'He writes a song';
    if ('gather' in effect) return `Puts in the dream: ${effect.gather}`;
    if ('closeWeek' in effect) return 'Ends the week';
    return JSON.stringify(effect);
  };
  return {
    // What an option gives is one of the story's effects, of the kinds the written chats allow.
    written: { kinds: written, read: (gift) => read(gift) as Picked<ChatGift> | null, make: (pick) => make(pick as Picked<Effect>) as ChatGift, describe: (gift) => describe(gift) },
    story: { kinds: story, read, make, describe },
    // The rest only plays: a line, a move, a sound.
    changes: (effect) => read(effect) !== null || ['join', 'changeStat', 'goTo', 'prompt', 'connect', 'compose', 'gather', 'closeWeek'].some((key) => key in effect),
  };
}
