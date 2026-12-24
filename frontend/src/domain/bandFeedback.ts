import { playsOf } from './band';
import { allHold } from './conditions';
import type { Content } from './content';
import type { GameState } from './state';
import { statValue } from './stats';
import type { MemberMood } from './weeks';

/**
 * Plain-word, digit-free band and rehearsal feedback for Nina (crowd/vibe/human lens) and
 * Mr P. Ano (producer/musical/instrument lens). Never leaks raw stat numbers.
 */

export interface BandMoodInfo {
  mood: MemberMood;
  reasons: string[];
  dislikesInBand: string[];
  neglected: boolean;
}

export type MoodLookup = (characterId: string) => BandMoodInfo;

function characterName(content: Content, id: string): string {
  return Object.hasOwn(content.characters, id) ? content.characters[id]!.name : id;
}

function instrumentName(content: Content, id: string): string {
  return Object.hasOwn(content.instruments, id) ? content.instruments[id]!.name : id;
}

/** Best instrument a character plays (highest skill), excluding lead-guitar for Jimi until redeemed. */
function bestInstrumentOf(content: Content, state: GameState, characterId: string): { instrument: string; skill: number } | undefined {
  const plays = Object.hasOwn(content.characters, characterId) ? content.characters[characterId]!.plays : undefined;
  if (!plays?.length) return undefined;
  const allowed = plays.filter(
    (p) => !(characterId === 'jimi-hendricks' && p.instrument === 'lead-guitar' && state.flags['jimi-plays-lead'] !== true),
  );
  return allowed.reduce<{ instrument: string; skill: number } | undefined>(
    (best, p) => (!best || p.skill > best.skill ? { instrument: p.instrument, skill: p.skill } : best),
    undefined,
  );
}

/** Plain-word hint describing what an unhappy member's `happyWhen` condition wants. */
function wantsHint(content: Content, characterId: string): string | undefined {
  const happyWhen = Object.hasOwn(content.characters, characterId) ? content.characters[characterId]!.personality?.happyWhen : undefined;
  if (!happyWhen) return undefined;
  for (const c of happyWhen) {
    if ('stat' in c) {
      if (c.stat === 'looks') return 'wants a sharper stage look';
      if (c.stat === 'music-quality') return 'wants tighter playing and rehearsals';
      if (c.stat === 'lyrics') return 'wants a stronger new song';
      if (c.stat === 'online-presence') return 'wants more buzz online';
    }
  }
  return undefined;
}

/**
 * Concise, digit-free rehearsal & lineup observations sent to Nina and Mr P. Ano in AI chat
 * (`GameFacts.band_feedback`), covering who's shining, who's miscast/dragging, who's restless,
 * and what's missing.
 */
export function bandFeedbackFacts(content: Content, state: GameState, moodOf?: MoodLookup): string[] {
  if (state.band.length === 0) return [];
  const notes: string[] = [];

  // 1. Who is shining (high skill and happy).
  const stars = state.band.filter((m) => {
    const skill = playsOf(content, m.character, m.instrument)?.skill ?? 0;
    const mood = moodOf?.(m.character).mood ?? 'happy';
    return skill >= 4 && mood !== 'unhappy';
  });
  if (stars.length > 0) {
    const s = stars[0]!;
    notes.push(`${characterName(content, s.character)} is shining on ${instrumentName(content, s.instrument)}`);
  }

  // 2. Who is not pulling their weight / miscast on a weak instrument (skill <= 2).
  for (const m of state.band) {
    const skill = playsOf(content, m.character, m.instrument)?.skill ?? 0;
    if (skill <= 2) {
      const name = characterName(content, m.character);
      const inst = instrumentName(content, m.instrument).toLowerCase();
      const best = bestInstrumentOf(content, state, m.character);
      const alt =
        best && best.instrument !== m.instrument && best.skill > skill
          ? ` — much better on ${instrumentName(content, best.instrument).toLowerCase()}`
          : '';
      notes.push(`${name} is struggling on ${inst}${alt}`);
    }
  }

  // 3. Jimi stuck without her own red guitar.
  if (state.band.some((m) => m.character === 'jimi-hendricks') && state.flags['jimi-plays-lead'] !== true) {
    notes.push("Jimi Hen-dricks is holding back on borrowed gear while her own red guitar sits in Mr P. Ano's pawn window");
  }

  // 4. Band tensions, unmet ambitions, or neglect.
  for (const m of state.band) {
    const info = moodOf?.(m.character);
    const name = characterName(content, m.character);
    const personality = Object.hasOwn(content.characters, m.character)
      ? content.characters[m.character]!.personality
      : undefined;
    const dislikesInBand =
      info?.dislikesInBand ??
      (personality?.dislikes ?? [])
        .filter((id) => id !== m.character && state.band.some((other) => other.character === id))
        .map((id) => characterName(content, id));
    const termsUnmet = personality?.happyWhen !== undefined && !allHold(content, state, personality.happyWhen);
    if (dislikesInBand.length > 0) {
      notes.push(`${name} is clashing with ${dislikesInBand[0]} in the band`);
    } else if (termsUnmet) {
      const want = wantsHint(content, m.character);
      if (want) notes.push(`${name} is restless and ${want}`);
    } else if (info?.neglected) {
      notes.push(`${name} feels left out and needs a chat or rehearsal`);
    }
  }

  // 5. Missing arrangement roles (rhythm & low end).
  if (state.band.length >= 2) {
    const hasDrums = state.band.some((m) => m.instrument === 'drums' || m.instrument === 'hand-drums');
    const hasBass = state.band.some((m) => m.instrument === 'bass' || m.instrument === 'double-bass');
    if (!hasDrums) notes.push("nobody's keeping a proper beat — missing drums or hand drums");
    if (!hasBass) notes.push('the sound is thin underneath — missing bass or double bass');
  }

  // 6. Weakest overall pillar of the act (indirectly phrased).
  if (state.flags['wrote-act2-song'] !== true || state.flags['new-song-fresh'] !== true) {
    notes.push('the set could use a fresh dreamed song for the crowd');
  } else if (statValue(content, state, 'looks') < 60) {
    notes.push('the band look is still plain — the High Street clothes rail would sharpen it');
  } else if (state.flags['band-photos'] !== true || statValue(content, state, 'online-presence') < 60) {
    notes.push('folk online barely see the band — a photo shoot or reposts would bring followers');
  }

  return notes.slice(0, 6);
}

/**
 * Spoken in-world band critique for scripted rehearsal beats:
 * - `{bandCritique:nina}`: Nina's candid crowd/vibe/bandmate read during free basement rehearsal.
 * - `{bandCritique:pano}`: Mr P. Ano's sharp producer/instrument ear during paid back-room rehearsal.
 */
export function bandCritiqueLine(
  content: Content,
  state: GameState,
  voice: 'nina' | 'pano',
  moodOf?: MoodLookup,
): string {
  if (state.band.length === 0) {
    return voice === 'nina'
      ? "Get a musician beside you first, kid, then I'll tell you how you sound."
      : 'Bring a band into the back room first, love.';
  }

  const weak = state.band.find((m) => (playsOf(content, m.character, m.instrument)?.skill ?? 0) <= 2);
  const star = state.band.find((m) => (playsOf(content, m.character, m.instrument)?.skill ?? 0) >= 4);
  const hasDrums = state.band.some((m) => m.instrument === 'drums' || m.instrument === 'hand-drums');
  const hasBass = state.band.some((m) => m.instrument === 'bass' || m.instrument === 'double-bass');
  const jimiBorrowed =
    state.band.some((m) => m.character === 'jimi-hendricks') && state.flags['jimi-plays-lead'] !== true;

  if (voice === 'pano') {
    const parts: string[] = [];
    if (star) {
      parts.push(
        `${characterName(content, star.character)} is locked in on ${instrumentName(content, star.instrument).toLowerCase()}—carrying the whole room.`,
      );
    }
    if (weak) {
      const name = characterName(content, weak.character);
      const inst = instrumentName(content, weak.instrument).toLowerCase();
      const best = bestInstrumentOf(content, state, weak.character);
      const swap =
        best && best.instrument !== weak.instrument && best.skill > (playsOf(content, weak.character, weak.instrument)?.skill ?? 0)
          ? ` Ask them to switch to ${instrumentName(content, best.instrument).toLowerCase()}—that's where they shine.`
          : ' They need a steadier hand on that instrument.';
      parts.push(`Honestly? ${name} isn't pulling their weight on ${inst}.${swap}`);
    } else if (jimiBorrowed) {
      parts.push("Jimi's holding back on borrowed gear—redeem her red guitar from my window and she'll blow the roof off on lead.");
    } else if (state.band.length >= 2 && !hasDrums) {
      parts.push("Lovely chords, love, but nobody's keeping time—get someone on drums or hand drums.");
    } else if (state.band.length >= 2 && !hasBass) {
      parts.push('All top, no bottom—bring in a bass or double bass to anchor the sound.');
    } else if (parts.length === 0) {
      parts.push('Clean changes and solid tone, love. Keep working new songs in here and you will sound like headliners.');
    } else {
      parts.push('Everyone else is pulling together—that sound is getting properly tight.');
    }
    return parts.join(' ');
  }

  // Nina's human / crowd / vibe feedback in the basement.
  const parts: string[] = [];
  if (moodOf) {
    const feuding = state.band.find((m) => moodOf(m.character).dislikesInBand.length > 0);
    const unhappy = state.band.find((m) => moodOf(m.character).mood === 'unhappy');
    if (feuding) {
      const info = moodOf(feuding.character);
      parts.push(
        `Heads up, kid—${characterName(content, feuding.character)} was glaring at ${info.dislikesInBand[0]} all afternoon. Watch that tension.`,
      );
    } else if (unhappy) {
      const want = wantsHint(content, unhappy.character);
      const name = characterName(content, unhappy.character);
      parts.push(
        want
          ? `${name}'s looking restless—they ${want.replace(/^wants\b/, 'want')}.`
          : `${name}'s been a bit quiet lately, kid. Glad you got them down here to jam.`,
      );
    }
  }
  if (weak && parts.length === 0) {
    const name = characterName(content, weak.character);
    const inst = instrumentName(content, weak.instrument).toLowerCase();
    parts.push(`${name} looked a bit lost on ${inst}, kid—maybe ask them to switch to what they play best.`);
  } else if (star && parts.length === 0) {
    parts.push(
      `${characterName(content, star.character)} on ${instrumentName(content, star.instrument).toLowerCase()} really lit up the basement.`,
    );
  }

  if (state.flags['wrote-act2-song'] !== true || state.flags['new-song-fresh'] !== true) {
    parts.push('The crowd knows the old set by heart—dream up a fresh song for the weekend.');
  } else if (statValue(content, state, 'looks') < 60) {
    parts.push('You sound good, kid, though the jumper still says Literal Village—try the High Street clothes rail.');
  } else if (state.flags['band-photos'] !== true) {
    parts.push("Folk online still haven't seen you all together—grab a band photo shoot.");
  } else if (state.band.length < 3) {
    parts.push('One or two more faces on that stage and the basement will be shaking.');
  } else if (parts.length < 2) {
    parts.push('Keep this up and the regulars will be queuing up the stairs on show night.');
  }
  return parts.join(' ');
}

const BAND_CRITIQUE_PLACEHOLDER = /\{bandCritique:(nina|pano)\}/g;

/** Substitutes `{bandCritique:nina}` and `{bandCritique:pano}` in spoken lines. */
export function withBandCritique(
  content: Content,
  state: GameState,
  text: string,
  moodOf?: MoodLookup,
): string {
  if (!text.includes('{bandCritique:')) return text;
  return text.replace(BAND_CRITIQUE_PLACEHOLDER, (_, voice: 'nina' | 'pano') =>
    bandCritiqueLine(content, state, voice, moodOf),
  );
}
