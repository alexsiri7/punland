import { CHAT_GIFTS, type ChatGift, type Condition, type Content, type Effect, goalTree, holds, type GameState } from '../domain';
import type { Picker } from '../presentation/ui';

/**
 * The conditions Edit chat sets on an option (scenes spec, "Fixing a chat", Alex 2026-12-22), put
 * in words. Those about one thing (an item he has, a goal reached) can be picked; any other
 * condition the option already has is told in words and kept as it is.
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
  { key: 'wearing', is: 'he is wearing', not: 'he isn’t wearing' },
  { key: 'flag', is: 'the story flag is set:', not: 'the story flag isn’t set:' },
] as const;

const short = (text: string): string => (text.length > 80 ? `${text.slice(0, 77).trimEnd()}…` : text);

/** Every flag the content tests or sets, in order of name. */
function flagsOf(content: Content): string[] {
  const flags = new Set<string>();
  const read = (value: unknown): void => {
    if (typeof value !== 'object' || value === null) return;
    if (!Array.isArray(value)) {
      const { flag, set } = value as { flag?: unknown; set?: unknown };
      if (typeof flag === 'string') flags.add(flag);
      if (typeof set === 'string') flags.add(set);
    }
    Object.values(value).forEach(read);
  };
  read(content);
  return [...flags].sort();
}

type Key = (typeof KINDS)[number]['key'];

/** What a condition of each kind can be about, by id, with the name it goes by. */
function thingsOf(content: Content): Record<Key, readonly { id: string; name: string }[]> {
  const byName = (list: { id: string; name: string }[]) => list.sort((a, b) => a.name.localeCompare(b.name));
  const items = byName(Object.entries(content.items).map(([id, { name }]) => ({ id, name })));
  const characters = byName(Object.values(content.characters).map(({ id, name }) => ({ id, name })));
  const goals = content.acts.flatMap((act) => goalTree(act).map(({ goal }) => ({ id: goal.id as string, name: `${goal.name} (${act.name})` })));
  return {
    has: items,
    known: byName(Object.values(content.knowledge).map(({ id, fact }) => ({ id, name: short(fact) }))),
    goal: goals,
    shown: goals,
    act: content.acts.map(({ id, name }) => ({ id, name: content.acts.filter((a) => a.name === name).length > 1 ? `${name} (${id})` : name })),
    talked: characters,
    named: characters,
    inBand: characters.filter(({ id }) => (content.characters[id]?.plays?.length ?? 0) > 0),
    visited: byName(Object.entries(content.rooms).map(([id, { place }]) => ({ id, name: place.name }))),
    wearing: items,
    flag: flagsOf(content).map((id) => ({ id, name: id })),
  };
}

/** The kind and thing of a condition that can be picked; null for any other. */
function picked(condition: Condition): { kind: string; thing: string } | null {
  const negated = 'not' in condition;
  const inner = (negated ? condition.not : condition) as Record<string, unknown>;
  const keys = Object.keys(inner);
  const kind = KINDS.find(({ key }) => keys.length === 1 && keys[0] === key);
  const thing = kind && inner[kind.key];
  return kind && typeof thing === 'string' ? { kind: `${negated ? 'not:' : ''}${kind.key}`, thing } : null;
}

export function conditionPicker(content: Content, state: GameState): Picker<Condition> {
  const things = thingsOf(content);
  const describe = (condition: Condition): string => {
    const pick = picked(condition);
    if (pick) {
      const key = pick.kind.replace(/^not:/, '') as Key;
      const kind = KINDS.find((k) => k.key === key)!;
      return `${key === pick.kind ? kind.is : kind.not} ${things[key].find(({ id }) => id === pick.thing)?.name ?? pick.thing}`;
    }
    if ('any' in condition) return condition.any.map(describe).join(', or ');
    if ('not' in condition) return `not (${describe(condition.not)})`;
    if ('bandNamed' in condition) return 'the band has a name';
    if ('showNight' in condition) return 'it is show night';
    if ('stat' in condition && typeof condition.atLeast === 'number') return `${content.stats.find((s) => s.id === condition.stat)?.name ?? condition.stat} is at least ${condition.atLeast}`;
    if ('bandHas' in condition) return `someone in the band plays ${content.instruments[condition.bandHas]?.name ?? condition.bandHas}${condition.skill === undefined ? '' : ` at ${condition.skill} or better`}`;
    if ('rank' in condition) return `${condition.entry} is number ${condition.atMost} or better on ${content.rankings[condition.rank]?.name ?? condition.rank}`;
    for (const [key, name] of [['bandSize', 'band members'], ['songs', 'songs written'], ['week', 'the week'], ['day', 'the day']] as const) {
      const range = (condition as Record<string, unknown>)[key] as { atLeast?: number; atMost?: number } | undefined;
      if (!range) continue;
      return `${name}: ${[range.atLeast !== undefined && `at least ${range.atLeast}`, range.atMost !== undefined && `at most ${range.atMost}`].filter(Boolean).join(', ')}`;
    }
    return JSON.stringify(condition);
  };
  return {
    kinds: KINDS.flatMap(({ key, is, not }) => [
      { id: key, label: is, things: things[key] },
      { id: `not:${key}`, label: not, things: things[key] },
    ]),
    read: picked,
    make: (kind, thing) => {
      const condition = { [kind.replace(/^not:/, '')]: thing } as unknown as Condition;
      return kind.startsWith('not:') ? { not: condition } : condition;
    },
    describe,
    holds: (condition) => holds(content, state, condition),
  };
}

/** When a stage plays, in words: "it is Act 2: Building the career; …". */
export const stageContext = (picker: Picker<Condition>, when: readonly Condition[] | undefined): string =>
  (when?.length ?? 0) === 0 ? 'any time' : when!.map(picker.describe).join('; ');

/** The places on the map a flag shows, by that flag (one shown by having been there can't be given). */
function placesOf(content: Content): { id: string; name: string }[] {
  const rooms = new Set(Object.values(content.worlds).flatMap((world) => ('map' in world && typeof world.map === 'string' ? [world.map] : [])));
  return [...rooms, 'map'].flatMap((room) => (Object.hasOwn(content.rooms, room) ? content.rooms[room]!.hotspots : [])).flatMap((hotspot) => {
    const shown = hotspot.presentWhen?.length === 1 ? hotspot.presentWhen[0]! : undefined;
    return shown && 'flag' in shown && (shown.is ?? true) === true && hotspot.name !== undefined ? [{ id: shown.flag, name: hotspot.name }] : [];
  });
}

/** What an option can give, and how it reads. */
export function giftPicker(content: Content): Picker<ChatGift> & { effects(effects: readonly Effect[]): string[] } {
  const things = thingsOf(content);
  const places = placesOf(content);
  const hidden = new Set<string>(content.acts.flatMap((act) => goalTree(act).filter(({ goal, above }) => goal.hidden || above.some((g) => g.hidden)).map(({ goal }) => goal.id)));
  const kinds = [
    { id: 'give', label: 'Gives the item', things: things.has },
    { id: 'addGoal', label: 'Adds the objective', things: things.goal.filter(({ id }) => hidden.has(id)) },
    { id: 'reachGoal', label: 'Completes the objective', things: things.goal },
    { id: 'place', label: 'Puts on the map', things: places },
    { id: 'learn', label: 'Tells him that', things: things.known },
    { id: 'set', label: 'Sets the story flag', things: things.flag },
  ];
  const read = (gift: ChatGift): { kind: string; thing: string } | null => {
    if ('set' in gift) return gift.to !== true ? null : { kind: places.some(({ id }) => id === gift.set) ? 'place' : 'set', thing: gift.set };
    const kind = (['give', 'addGoal', 'reachGoal', 'learn'] as const).find((key) => key in gift)!;
    return { kind, thing: (gift as unknown as Record<string, string>)[kind]! };
  };
  const describe = (gift: ChatGift): string => {
    const pick = read(gift);
    if (!pick) return JSON.stringify(gift);
    const kind = kinds.find(({ id }) => id === pick.kind)!;
    return `${kind.label.toLowerCase()} ${kind.things.find(({ id }) => id === pick.thing)?.name ?? things.goal.find(({ id }) => id === pick.thing)?.name ?? pick.thing}`;
  };
  return {
    kinds,
    read,
    make: (kind, thing) => (kind === 'place' || kind === 'set' ? { set: thing, to: true } : ({ [kind]: thing } as unknown as ChatGift)),
    describe,
    // What the story gives: a fact's own effects too, and nothing that is only staging.
    effects: (effects) =>
      effects.flatMap((effect) => {
        if (!CHAT_GIFTS.some((kind) => kind in effect)) return [];
        const more = 'learn' in effect ? (content.knowledge[effect.learn]?.effects ?? []) : [];
        return [effect, ...more].filter((e): e is ChatGift => CHAT_GIFTS.some((kind) => kind in e)).map(describe);
      }),
  };
}
