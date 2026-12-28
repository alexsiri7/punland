import { allHold, holds } from './conditions';
import {
  type Character,
  type CharacterId,
  CHOICE_TOKEN,
  type Condition,
  type Content,
  type Deal,
  type InstrumentId,
  type ModelId,
} from './content';
import { dealState, isJoinDeal } from './deals';
import type { GameState } from './state';
import { dayActionBlocked, hasEndDay, isDayOver, isShowNight } from './weeks';

/** One instrument a musician plays, with its qualitative skill label (never raw numbers). */
export interface HangoutInstrument {
  id: InstrumentId;
  name: string;
  skill: number;
  label: string;
}

/** One ready recruitment choice for an approaching musician. */
export interface RecruitOption {
  dealId: string;
  instrument: InstrumentId;
  instrumentName: string;
  skill: number;
  skillLabel: string;
  /** True when the underlying deal uses `choose: { from: 'plays' }` (`$choice`). */
  isChoice: boolean;
  /** Whether taking them on is the day's big action: the button says so. */
  endsDay: boolean;
  /** Celebratory line spoken when recruited via this deal. */
  line: string;
}

/** A free musician hanging out in the Online Greenroom. */
export interface HangoutMusician {
  id: CharacterId;
  name: string;
  model: ModelId;
  plays: readonly HangoutInstrument[];
  /** True when at least one join deal is currently ready: the musician approaches the player. */
  approaching: boolean;
  /** Ready instrument choices when `approaching` is true; empty otherwise. */
  readyOptions: readonly RecruitOption[];
  /** Friendly qualitative requirement pills (zero exact numbers) when not yet approaching. */
  requirements: readonly string[];
}

const STAT_HINTS: Readonly<Record<string, string>> = {
  followers: 'More followers',
  score: 'Bigger reputation',
  practice: 'More practice',
  'music-quality': 'Tighter sound',
  looks: 'More stage presence',
  instruments: 'Better gear',
  'online-presence': 'Bigger online buzz',
  lyrics: 'Stronger lyrics',
  'street-buzz': 'More street buzz',
  money: 'More punds',
  musicians: 'Bigger band',
};

/** Qualitative label for a musician's instrument skill (1–5), with zero numbers. */
export function skillLabel(skill: number): string {
  if (skill <= 1) return 'Dabbler';
  if (skill === 2) return 'Steady';
  if (skill === 3) return 'Solid';
  if (skill === 4) return 'Standout';
  return 'Virtuoso';
}

function isSelfInBand(characterId: string, condition: Condition): boolean {
  return 'inBand' in condition && condition.inBand === characterId;
}

function isNotSelfInBand(characterId: string, condition: Condition): boolean {
  return 'not' in condition && 'inBand' in condition.not && condition.not.inBand === characterId;
}

/**
 * Whether `deal` recruits a free character into the band (as opposed to switching an already-joined
 * band member's instrument).
 */
export function isRecruitDeal(characterId: string, deal: Deal): boolean {
  if (!isJoinDeal(deal)) return false;
  const requiresSelfInBand =
    (deal.when ?? []).some((c) => isSelfInBand(characterId, c)) ||
    (deal.requires ?? []).some((c) => isSelfInBand(characterId, c));
  return !requiresSelfInBand;
}

/** All recruitment deals of `characterId` (excluding in-band instrument switches). */
export function joinDealsOf(content: Content, characterId: string): Deal[] {
  const char = Object.hasOwn(content.characters, characterId) ? content.characters[characterId] : undefined;
  return (char?.deals ?? []).filter((deal) => isRecruitDeal(characterId, deal));
}

function instrumentNameOf(content: Content, id: string): string {
  return Object.hasOwn(content.instruments, id) ? content.instruments[id]!.name : id;
}

function characterNameOf(content: Content, id: string): string {
  return Object.hasOwn(content.characters, id) ? content.characters[id]!.name : id;
}

function itemNameOf(content: Content, id: string): string {
  return Object.hasOwn(content.items, id) ? content.items[id]!.name : id;
}

function statNameOf(content: Content, id: string): string {
  return content.stats.find((s) => s.id === id)?.name ?? id;
}

/** The pill of a musician who wants a thing brought first, unnamed. */
const BRING_SOMETHING = 'Wants something you could bring';

/**
 * Whether `character` has another deal that sets `flag` to true and requires showing/carrying an item:
 * it wants something brought to it (e.g. Ozzy's `ozzy-fed`, the cookie). The card says so without
 * naming the item: which one is the puzzle, and the character hints at it itself.
 */
function wantsItem(character: Character | undefined, flag: string): boolean {
  for (const deal of character?.deals ?? []) {
    const setsFlag = deal.gives.effects.some((e) => 'set' in e && e.set === flag && e.to === true);
    if (!setsFlag) continue;
    if (deal.show?.length || (deal.requires ?? []).some((c) => 'has' in c)) return true;
  }
  return false;
}

/** Whether a condition tree contains an `ago` cooldown check. */
function containsAgo(condition: Condition): boolean {
  if ('ago' in condition) return true;
  if ('not' in condition) return containsAgo(condition.not);
  if ('any' in condition) return condition.any.some(containsAgo);
  return false;
}

/**
 * Translates one unmet condition into a short, friendly qualitative pill with ZERO exact numbers.
 * Returns `null` for self-membership guards that are irrelevant to a free musician.
 */
function describeUnmetCondition(
  content: Content,
  state: GameState,
  character: Character,
  condition: Condition,
): string | null {
  if (isNotSelfInBand(character.id, condition)) return null;

  if ('stat' in condition) {
    return Object.hasOwn(STAT_HINTS, condition.stat)
      ? STAT_HINTS[condition.stat]!
      : `More ${statNameOf(content, condition.stat).toLowerCase()}`;
  }
  if ('bandSize' in condition) {
    if (condition.bandSize.atMost !== undefined && state.band.length > condition.bandSize.atMost) {
      return 'Smaller band';
    }
    return 'Bigger band';
  }
  if ('has' in condition) return `Needs ${itemNameOf(content, condition.has)}`;
  if ('pickedUp' in condition) return `Find ${itemNameOf(content, condition.pickedUp)}`;
  if ('wearing' in condition) return `Wear ${itemNameOf(content, condition.wearing)}`;
  if ('inBand' in condition) return `Wants ${characterNameOf(content, condition.inBand)} in band`;
  if ('bandHas' in condition) return `Needs ${instrumentNameOf(content, condition.bandHas).toLowerCase()} in band`;
  if ('bandNamed' in condition) return 'Name your band';
  if ('songs' in condition) return 'Write a song first';
  if ('showNight' in condition) return 'On show night';
  if ('dayOver' in condition) return 'End of the day';
  if ('ago' in condition) return 'Needs a couple of days';
  if ('rank' in condition) return 'Higher on the charts';
  if ('goal' in condition) return 'Finish an open goal first';
  if ('act' in condition) return 'Not recruiting yet';
  if ('talked' in condition) return `Chat with ${characterNameOf(content, condition.talked)} first`;
  if ('flag' in condition) {
    const want = condition.is ?? true;
    if (want && wantsItem(character, condition.flag)) return BRING_SOMETHING;
    return 'Not quite ready yet';
  }
  if ('not' in condition) {
    const inner = condition.not;
    if ('inBand' in inner) {
      if (inner.inBand === character.id) return null;
      return `Won't play with ${characterNameOf(content, inner.inBand)}`;
    }
    if ('showNight' in inner) return 'Not on show night';
    if ('dayOver' in inner) return 'Wait until tomorrow';
    if ('flag' in inner) {
      if (inner.flag === 'sold-out') return "Won't play for sellouts";
      return 'Not on your current terms';
    }
    if ('bandNamed' in inner) return 'Keep the band unnamed';
    return 'Not quite ready yet';
  }
  if ('any' in condition) {
    if (containsAgo(condition)) return 'Needs a couple of days';
    const firstUnmet = condition.any.find((c) => !holds(content, state, c));
    if (firstUnmet) return describeUnmetCondition(content, state, character, firstUnmet);
    return 'Not quite ready yet';
  }
  return 'Not quite ready yet';
}

/**
 * Derives short, friendly, qualitative requirement pills (ZERO exact numbers) for a free musician
 * from their recruitment deal's `requires`, `when`, `show`, and `character.stays`.
 */
export function qualitativeRequirements(
  content: Content,
  state: GameState,
  characterId: string,
): string[] {
  const character = Object.hasOwn(content.characters, characterId) ? content.characters[characterId] : undefined;
  if (!character) return [];
  const deals = joinDealsOf(content, characterId);
  if (deals.length === 0) return ['Not recruiting yet'];

  // Prefer a deal whose `when` gate currently holds; otherwise inspect the first recruitment deal.
  const activeDeal =
    deals.find((d) => {
      const otherWhen = (d.when ?? []).filter((c) => !isNotSelfInBand(characterId, c));
      return allHold(content, state, otherWhen);
    }) ?? deals[0]!;

  const pills: string[] = [];
  const add = (pill: string | null) => {
    if (!pill) return;
    // Hard invariant: never expose raw digits in qualitative pills.
    const clean = /\d/.test(pill) ? 'Not quite ready yet' : pill;
    if (!pills.includes(clean)) pills.push(clean);
  };

  for (const cond of activeDeal.when ?? []) {
    if (isNotSelfInBand(characterId, cond)) continue;
    if (!holds(content, state, cond)) add(describeUnmetCondition(content, state, character, cond));
  }

  for (const cond of activeDeal.requires ?? []) {
    if (isNotSelfInBand(characterId, cond)) continue;
    if (!holds(content, state, cond)) add(describeUnmetCondition(content, state, character, cond));
  }

  for (const cond of character.stays ?? []) {
    if (!holds(content, state, cond)) add(describeUnmetCondition(content, state, character, cond));
  }

  if (activeDeal.show?.length && !activeDeal.show.some((id) => state.inventory.carried.includes(id))) {
    add(BRING_SOMETHING);
  }

  if (dayActionBlocked(content, state) && hasEndDay(content, activeDeal.gives.effects)) {
    if (isShowNight(content, state)) add('Not on show night');
    else if (isDayOver(state)) add('Wait until tomorrow');
  }

  return pills.length > 0 ? pills : ['Not quite ready yet'];
}

/** Ready recruitment options for a free musician right now. */
function readyOptionsOf(content: Content, state: GameState, character: Character): RecruitOption[] {
  const plays = character.plays ?? [];
  const options: RecruitOption[] = [];
  const seenInstruments = new Set<string>();

  for (const deal of joinDealsOf(content, character.id)) {
    if (dealState(content, state, character.id, deal) !== 'ready') continue;
    if (deal.choose?.from === 'plays') {
      const sortedPlays = [...plays].sort((a, b) => b.skill - a.skill);
      for (const play of sortedPlays) {
        if (seenInstruments.has(play.instrument)) continue;
        seenInstruments.add(play.instrument);
        options.push({
          dealId: deal.id,
          instrument: play.instrument,
          instrumentName: instrumentNameOf(content, play.instrument),
          skill: play.skill,
          skillLabel: skillLabel(play.skill),
          isChoice: true,
          endsDay: hasEndDay(content, deal.gives.effects),
          line: deal.gives.line,
        });
      }
      continue;
    }
    const joinEffect = deal.gives.effects.find(
      (e): e is Extract<typeof e, { join: CharacterId; as: InstrumentId | typeof CHOICE_TOKEN }> =>
        'join' in e && e.join === character.id && e.as !== CHOICE_TOKEN,
    );
    if (!joinEffect) continue;
    const instrument = joinEffect.as as InstrumentId;
    if (seenInstruments.has(instrument)) continue;
    seenInstruments.add(instrument);
    const skill = plays.find((p) => p.instrument === instrument)?.skill ?? 1;
    options.push({
      dealId: deal.id,
      instrument,
      instrumentName: instrumentNameOf(content, instrument),
      skill,
      skillLabel: skillLabel(skill),
      isChoice: false,
      endsDay: hasEndDay(content, deal.gives.effects),
      line: deal.gives.line,
    });
  }

  return options.sort((a, b) => b.skill - a.skill);
}

/**
 * All currently free musicians (characters with `plays.length > 0` who are NOT in `state.band`),
 * sorted with approaching musicians first, then fewest unmet requirements, then by name.
 */
export function freeMusicians(content: Content, state: GameState): HangoutMusician[] {
  const inBand = new Set(state.band.map((m) => m.character));
  const list: HangoutMusician[] = [];

  for (const character of Object.values(content.characters)) {
    if (!character.plays?.length) continue;
    if (inBand.has(character.id)) continue;

    const plays: HangoutInstrument[] = [...character.plays]
      .sort((a, b) => b.skill - a.skill)
      .map((p) => ({
        id: p.instrument,
        name: instrumentNameOf(content, p.instrument),
        skill: p.skill,
        label: skillLabel(p.skill),
      }));

    const readyOptions = readyOptionsOf(content, state, character);
    const approaching = readyOptions.length > 0;
    const requirements = approaching ? [] : qualitativeRequirements(content, state, character.id);

    list.push({
      id: character.id,
      name: character.name,
      model: character.model,
      plays,
      approaching,
      readyOptions,
      requirements,
    });
  }

  return list.sort((a, b) => {
    if (a.approaching !== b.approaching) return a.approaching ? -1 : 1;
    if (a.requirements.length !== b.requirements.length) return a.requirements.length - b.requirements.length;
    return a.name.localeCompare(b.name);
  });
}

/** Free musicians who currently match all join requirements and are approaching the player. */
export function approachingMusicians(content: Content, state: GameState): HangoutMusician[] {
  return freeMusicians(content, state).filter((m) => m.approaching);
}
