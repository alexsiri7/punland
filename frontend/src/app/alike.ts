/**
 * Whether two things the cat can say ask the same, though in other words. The story's own questions
 * and each stage of a written chat are worded apart, so what holds at once can hold the same
 * question twice ("Can you fix my guitar?", "My guitar's broken. Could you fix it?").
 */

/** Words that don't say what a question is about, as they are written: they are left out before the rest are cut to their stems. */
const FILLER = new Set(
  (
    "a an the this that that's these those there there's they're here i i'm i've you you're your my me we us our it its it's he she they them " +
    "is are was were be been am do does did don't doesn't didn't have has had haven't get got gotten can can't could will would should shall may might " +
    "to of in on at for from with by about around up out off down and or but so if then as than too also just really actually ever always still already keep " +
    "who who's whose what what's where where's when why how how's which please exactly any some all much many more " +
    "excuse sorry well hey oh deal story tell mean like days lot lots bunch stack pile"
  ).split(' '),
);

const stem = (word: string): string => (word.length > 4 ? word.replace(/'s$/, '').replace(/ly$/, '').replace(/(ing|ed|es|(?<!s)s|e)$/, '') : word.replace(/'s$/, ''));

const words = (text: string): string[] => text.toLowerCase().match(/[a-z][a-z'-]*/g) ?? [];

/** A name of several words inside a sentence ("Bark Anthony"), which counts as one word. */
const NAMES = /(?<=[a-z,'] )[A-Z][\w'-]*(?: [A-Z][\w'-]*)*/g;
const straight = (text: string): string => text.replace(/[’‘]/g, "'");

/** What a line is about: its words without the filler, cut to their stems. */
const subject = (text: string): Set<string> =>
  new Set(words(straight(text).replace(NAMES, (name) => name.replaceAll(' ', '-'))).filter((w) => !FILLER.has(w)).map(stem));

/** The names a line has, but for the one it may start with. */
const names = (text: string): string =>
  [...new Set((straight(text).match(NAMES) ?? []).filter((n) => !/^I\b/.test(n)).map((n) => n.toLowerCase().replace(/'s$/, '')))].sort().join();

/** What a line asks for, from its last sentence: who, where, how much..., a yes or no, or nothing. */
function kindOf(text: string): string {
  const last = straight(text).toLowerCase().trim().split(/[.!?…]\s+/).at(-1)!;
  const asks = /\b(how (?:much|many|long|old|often)|how|whose|who|what|where|when|why|which)\b/.exec(last);
  if (asks) return asks[1]!;
  return last.endsWith('?') ? 'yes-no' : 'none';
}

const shared = (a: ReadonlySet<string>, b: ReadonlySet<string>): number => [...a].filter((w) => b.has(w)).length;
/** How much of two sets of words is in both, from 0 to 1. */
const overlap = (a: ReadonlySet<string>, b: ReadonlySet<string>): number => shared(a, b) / (a.size + b.size - shared(a, b));

/**
 * Whether two lines ask the same: about nearly the same things and the same names, for the same kind
 * of answer. With one thing in common ("this place"), the rest of the words must be near too.
 */
export function alike(a: string, b: string): boolean {
  const [one, other] = [subject(a), subject(b)];
  // "What do you do here?" has only words that say little: then it is all of them that count.
  if (one.size === 0 && other.size === 0) return kindOf(a) === kindOf(b) && overlap(new Set(words(straight(a))), new Set(words(straight(b)))) >= 0.6;
  const both = shared(one, other);
  // One that asks all of the other with a word more is near enough at half ("so loud", "singing so loudly").
  const near = both === Math.min(one.size, other.size) ? 0.5 : 0.6;
  if (both === 0 || overlap(one, other) < near || kindOf(a) !== kindOf(b) || names(a) !== names(b)) return false;
  return both > 1 || overlap(new Set(words(straight(a))), new Set(words(straight(b)))) >= 0.4;
}

/** Whether a question asks what one of the story's own does, maybe with more words around it. */
export function covers(story: string, ask: string): boolean {
  if (alike(story, ask)) return true;
  const own = subject(story);
  const both = shared(own, subject(ask));
  return both > 1 && both / own.size >= 0.6 && kindOf(story) === kindOf(ask);
}

const sentences = (text: string): string[] => text.split(/(?<=[.!?…])\s+/);

/**
 * Whether a character's reply tells again what another one of theirs did, in other words ("I sang
 * backing vocals in the big clubs..."): most of what it is about is in both, or a fair part when
 * the questions ask the same.
 */
export function retells(a: { ask: string; reply: string }, b: { ask: string; reply: string }): boolean {
  if (a.reply === b.reply) return true;
  // A catchphrase both end on tells nothing.
  const [ends, end] = [sentences(a.reply), sentences(b.reply)];
  while (ends.length > 1 && end.length > 1 && ends.at(-1) === end.at(-1)) {
    ends.pop();
    end.pop();
  }
  const [one, other] = [subject(ends.join(' ')), subject(end.join(' '))];
  const both = shared(one, other);
  const share = both / Math.min(one.size, other.size);
  return alike(a.ask, b.ask) ? both >= 3 && share >= 0.35 : both >= 4 && share >= 0.4;
}
