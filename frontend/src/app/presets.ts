import type { Condition, Content, GameState } from '../domain';
import { allHold, meeting } from '../rules';
import { startState } from './draft';
import type { Begin } from './game';

/**
 * A playtest preset (scenes spec, "Playtest presets"): a ready-made game to start from, on the dev
 * site and in local builds, like a save made at that point. It starts in `act`, as a Play from
 * Annie of that act does (its startWith, every goal of the acts before it reached), in `room` or
 * the act's own start room; then the startWith of each act in `after` holds, in order, and last
 * every condition in `when` (rules `meeting`). With `opening` the act's onStart plays first;
 * otherwise the room's cutscene whose conditions hold, if any, as on arriving.
 */
export interface Preset {
  id: string;
  name: string;
  /** One line on what is set up and what to try. */
  about: string;
  act: string;
  room?: string;
  after?: readonly string[];
  when: readonly Condition[];
  opening?: true;
}

/**
 * Conditions written with plain ids: content's ids are branded once it is checked, and a preset
 * that names an id the game hasn't is refused by presetState, not by the compiler.
 */
type Loose = Record<string, unknown>;
const when = (...list: (Loose | Loose[])[]): Condition[] => list.flat() as unknown as Condition[];

/** The facts of having met someone and heard their name, together. */
const met = (character: string): Loose[] => [{ talked: character }, { named: character }];

/**
 * What Paws remembers by the case board, to write the dream's song from (Alex 2026-12-13): the
 * time out at home, the glasses he hides behind, storming out on the Song Master and the fear he
 * lost him and let him down, then the case. Learned in this order in play, so the songbook offers them.
 */
const ACT3_MEMORIES = [
  'mem-time-out',
  'mem-stormed-out',
  'mem-lost-him',
  'mem-glasses',
  'mem-detectives',
  'mem-paw-print',
  'mem-old-songs',
  'mem-cheese-fridge',
  'mem-chewed-cuffs',
  'mem-notepad',
];

/** Act 3 up to the case board: everything found, every band member interviewed, the pass in the bag. */
const ACT3_INTERVIEWS = [
  'bob-marrow',
  'mariah-carrot',
  'hare-styles',
  'kurt-cobbain',
  'jimi-hendricks',
  'elvis-parsley',
  'frank-sinatrout',
  'ozzy-owlsbourne',
];

/**
 * Act 4's endings (acts.json, act 4's next): which flag sends the Encore on to each one. Act 3's
 * prime slot sets the flag from the highest stat; the studio's comes from selling out to the Colonel.
 */
const ENDINGS: readonly (readonly [string, string | undefined, string])[] = [
  ['studio', 'sold-out', "the Colonel's studio: say yes for the jingle ending, break the contract to go home"],
  ['star', 'ending-looks', "the star's flat and Pidge Hilton's interview"],
  ['online', 'ending-online', 'the feed and the photo booth'],
  ['songwriter', 'ending-lyrics', 'the High Street and the dream with the Song Master'],
  ['band', undefined, 'backstage and the stadium'],
];

export const PRESETS: readonly Preset[] = [
  {
    id: 'amps',
    name: 'Act 1: the amps puzzle',
    about: 'In the Holding Pen with the amp manual. The bartender has offered the trial chores. Look at the amps.',
    act: '1',
    room: 'holding-pen',
    when: when(
      { flag: 'arrived' },
      { has: 'map' },
      { flag: 'crows-marked' },
      { flag: 'crows-explained' },
      { flag: 'talked-sheryl-caw' },
      { flag: 'talked-second-crow' },
      { flag: 'talked-third-crow' },
      { flag: 'job-offered' },
      { goal: 'arrival' },
      { goal: 'go-crows' },
      { goal: 'meet-crows' },
      { shown: 'connect-amps' },
      { shown: 'clean-bathroom' },
      { shown: 'cook-for-chef' },
      { visited: 'pub' },
      { visited: 'music-shop' },
      { has: 'amp-manual' },
      met('bartender'),
    ),
  },
  {
    id: 'crows-and-job',
    name: 'Act 1: the crows and the job, all asked',
    about:
      'In The Three Crows with every task given: all three crows have said what they want (a mended guitar, a song of his own, proof he lives here and a Punlander’s approval) and the bartender has offered the trial chores (the amps, the bathroom, the chef’s omelette).',
    act: '1',
    room: 'pub',
    when: when(
      { flag: 'arrived' },
      { has: 'map' },
      { flag: 'crows-marked' },
      { flag: 'crows-explained' },
      { known: 'mem-crows' },
      { flag: 'talked-sheryl-caw' },
      { flag: 'talked-second-crow' },
      { flag: 'talked-third-crow' },
      met('sheryl-caw'),
      met('second-crow'),
      met('third-crow'),
      { goal: 'arrival' },
      { goal: 'go-crows' },
      { goal: 'meet-crows' },
      { shown: 'fix-guitar' },
      { shown: 'own-song' },
      { shown: 'lives-here' },
      { shown: 'get-approval' },
      { flag: 'job-offered' },
      { shown: 'get-job' },
      { shown: 'do-chores' },
      { shown: 'connect-amps' },
      { shown: 'clean-bathroom' },
      { shown: 'cook-for-chef' },
      { visited: 'pub' },
      met('bartender'),
    ),
  },
  {
    id: 'after-sm-flat',
    name: "Act 3: after the Song Master's flat",
    about:
      'In the Song Master’s flat with Starchy and Husk, the crime scene just investigated: the cop’s keys, the dog’s print in the blood and the old songs found, Bark Anthony the suspect. Next: his house and the band.',
    act: '3',
    room: 'flat',
    when: when(
      { wearing: 'incognito-glasses' },
      { flag: 'lv-days' },
      ['mem-time-out', 'mem-stormed-out', 'mem-lost-him', 'mem-glasses', 'mem-detectives', 'mem-paw-print', 'mem-old-songs'].map(
        (id) => ({ known: id }),
      ),
      { flag: 'met-detectives' },
      { flag: 'back-in-punland' },
      { goal: 'find-out' },
      { goal: 'meet-detectives' },
      { goal: 'leave-home' },
      { goal: 'meet-at-station' },
      { flag: 'tried-sm-door' },
      { known: 'cop-has-keys' },
      { flag: 'cop-chatty' },
      { goal: 'get-keys' },
      { has: 'cop-keys' },
      { flag: 'crime-scene-entered' },
      { flag: 'clue-print' },
      { flag: 'clue-old-songs' },
      { known: 'bark-is-suspect' },
      { goal: 'find-suspect' },
      met('starchy'),
      met('husk'),
    ),
  },
  {
    id: 'case-board',
    name: "Act 3: Starchy & Husk's case board",
    about:
      'In the detectives’ office with every clue found, all the band interviewed, the backstage pass, the launch flyer, Bark’s lifted print and the notepad rubbing. The board opens. Paws remembers his time out, the glasses, storming out on the Song Master and the fear he lost him, for the song.',
    act: '3',
    room: 'detectives-office',
    when: when(
      { wearing: 'incognito-glasses' },
      { flag: 'lv-days' },
      ACT3_MEMORIES.map((id) => ({ known: id })),
      { flag: 'met-detectives' },
      { flag: 'back-in-punland' },
      { goal: 'find-out' },
      { goal: 'meet-detectives' },
      { goal: 'leave-home' },
      { goal: 'meet-at-station' },
      { goal: 'get-keys' },
      { goal: 'find-suspect' },
      { goal: 'find-motive' },
      ACT3_INTERVIEWS.map((c) => ({ goal: `interview-${c}` })),
      { goal: 'question-band' },
      { shown: 'talk-case' },
      { goal: 'get-pass' },
      { has: 'backstage-pass' },
      { has: 'launch-flyer' },
      { flag: 'clue-bark-print' },
      { flag: 'clue-rubbing' },
      met('starchy'),
      met('husk'),
    ),
  },
  {
    id: 'top-spot',
    name: 'Act 2: the top spot',
    about: 'The end of Act 2, the moment the band hits Number One on the Punland Charts: the feed shows it, then on to the Song Master.',
    act: '2',
    room: 'feed',
    when: when(
      { goal: 'help-close' },
      { shown: 'prime-slot' },
      { flag: 'online-open' },
      { flag: 'page-made' },
      { flag: 'band-name-asked' },
      { bandNamed: true },
      { flag: 'wrote-act2-song' },
      { inBand: 'jimi-hendricks' },
      { inBand: 'bob-marrow' },
      { inBand: 'kurt-cobbain' },
      // A band that earned it: a score over Hare Styles's, spread over the four, and a following.
      { stat: 'music-quality', atLeast: 300 },
      { stat: 'looks', atLeast: 250 },
      { stat: 'online-presence', atLeast: 300 },
      { stat: 'lyrics', atLeast: 200 },
      { stat: 'followers', atLeast: 1200 },
      { stat: 'posts', atLeast: 6 },
      { rank: 'charts', entry: 'paws', atMost: 1 },
      { flag: 'charts-top-news' },
      met('bartender'),
    ),
  },
  {
    id: 'act4-bond',
    name: "Act 4: the Encore, the bartender's heart won",
    about: 'Act 4 from its start with the bond with the bartender full (5 of 5), so she tells you her name.',
    act: '4',
    after: ['3'],
    when: when({ stat: 'bond', atLeast: 5 }, { inBand: 'jimi-hendricks' }, { inBand: 'bob-marrow' }, met('bartender')),
    opening: true,
  },
  {
    id: 'act4-friends',
    name: 'Act 4: the Encore, just friends',
    about: 'Act 4 from its start with no bond with the bartender at all, to compare.',
    act: '4',
    after: ['3'],
    when: when({ not: { stat: 'bond', atLeast: 1 } }, { inBand: 'jimi-hendricks' }, { inBand: 'bob-marrow' }, met('bartender')),
    opening: true,
  },
  ...ENDINGS.map(
    ([ending, flag, about]): Preset => ({
      id: `act4-${ending}`,
      name: `Act 4: the ${ending} ending`,
      about: `The Encore with the bartender's heart won (bond 5 of 5), then ${about}. Lower Bond in dev mode before saying goodnight for the other tiers.`,
      act: '4',
      after: ['3'],
      when: when(
        flag ? { flag } : [],
        { stat: 'bond', atLeast: 5 },
        { inBand: 'jimi-hendricks' },
        { inBand: 'bob-marrow' },
        met('bartender'),
      ),
      opening: true,
    }),
  ),
  {
    id: 'act2',
    name: 'Act 2: opening night',
    about: 'Act 2 from its start, everything from Act 1 done.',
    act: '2',
    when: [],
    opening: true,
  },
  {
    id: 'act3',
    name: 'Act 3: framed',
    about: 'Act 3 from its start, the morning after the Song Master went missing.',
    act: '3',
    when: [],
    opening: true,
  },
];

/**
 * The game `preset` starts, and how it begins, or why this game can't start it: an act, room or
 * id it names that this game hasn't (Annie's story moved on), or conditions that can't all hold.
 */
export function presetState(content: Content, preset: Preset): { state: GameState; begin: Begin } | { problem: string } {
  const start = startState(content, { act: preset.act, ...(preset.room === undefined ? {} : { room: preset.room }) });
  if ('problem' in start) return start;
  let state = start.state;
  for (const id of preset.after ?? []) {
    const act = content.acts.find((a) => a.id === id);
    if (!act) return { problem: `act "${id}" is not in this game` };
    state = meeting(content, state, act.startWith ?? []);
  }
  const missing = missingIds(content, preset.when);
  if (missing.length > 0) return { problem: `not in this game: ${missing.join(', ')}` };
  state = meeting(content, state, preset.when);
  if (!allHold(content, state, preset.when)) return { problem: "its conditions can't all hold at once" };
  return { state, begin: preset.opening ? { opening: true } : {} };
}

/** The items, characters, goals and stats `when` names that `content` hasn't. */
function missingIds(content: Content, when: readonly Condition[]): string[] {
  const goals = new Set<string>();
  const walk = (list: readonly { id: string; goals?: readonly unknown[] }[]) => {
    for (const g of list) {
      goals.add(g.id);
      walk((g.goals ?? []) as { id: string; goals?: readonly unknown[] }[]);
    }
  };
  for (const act of content.acts) walk(act.goals);
  const missing: string[] = [];
  const check = (condition: Condition): void => {
    if ('not' in condition) return check(condition.not);
    if ('any' in condition) return condition.any.forEach(check);
    const named = (kind: string, id: string, known: boolean) => {
      if (!known) missing.push(`${kind} "${id}"`);
    };
    if ('has' in condition) named('item', condition.has, Object.hasOwn(content.items, condition.has));
    else if ('wearing' in condition) named('item', condition.wearing, Object.hasOwn(content.items, condition.wearing));
    else if ('goal' in condition) named('goal', condition.goal, goals.has(condition.goal));
    else if ('shown' in condition) named('goal', condition.shown, goals.has(condition.shown));
    else if ('stat' in condition) named('stat', condition.stat, content.stats.some((s) => s.id === condition.stat));
    else if ('inBand' in condition) named('character', condition.inBand, Object.hasOwn(content.characters, condition.inBand));
    else if ('talked' in condition) named('character', condition.talked, Object.hasOwn(content.characters, condition.talked));
    else if ('named' in condition) named('character', condition.named, Object.hasOwn(content.characters, condition.named));
    else if ('known' in condition) named('knowledge', condition.known, Object.hasOwn(content.knowledge, condition.known));
    else if ('visited' in condition) named('room', condition.visited, Object.hasOwn(content.rooms, condition.visited));
  };
  when.forEach(check);
  return missing;
}
