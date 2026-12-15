import type { BandMember, Condition, Content, GameState } from '../domain';
import { allHold, bandHolds, goalsBefore, goalTree, hasMusiciansStat, highestOf, isDayOver, isShowNight, MUSICIANS_STAT, placeOf, playsOf, rankOf, statAmount, statValue, withStamp } from '../domain';

/**
 * `state` changed as little as it takes for every condition of `when` to hold, as if the player had
 * played that far: items in the bag, flags set, stats raised, goals reached or shown in their act
 * (or, for a goal of an act before the one being played, reached in that act: #479),
 * items worn (and so carried), rooms visited, knowledge given, musicians in the band, a place on a ranking, and the opposite for each `not`.
 * Conditions that contradict each other leave some unmet, which the caller checks.
 */
export function meeting(content: Content, state: GameState, when: readonly Condition[]): GameState {
  const s: GameState = {
    ...state,
    inventory: { carried: [...state.inventory.carried], pickedUp: [...state.inventory.pickedUp] },
    worn: [...(state.worn ?? [])],
    journey: { ...state.journey, gathered: [...state.journey.gathered] },
    flags: { ...state.flags },
    stats: { ...state.stats },
    goals: [...state.goals],
    addedGoals: [...state.addedGoals],
    visited: [...state.visited],
    known: [...(state.known ?? [])],
    band: [...state.band],
    met: { ...state.met },
  };
  const wanted: { condition: Condition; holds: boolean }[] = [];
  const flatten = (condition: Condition, holds: boolean): void => {
    if ('not' in condition) flatten(condition.not, !holds);
    else if ('any' in condition) {
      if (holds) {
        if (condition.any.length > 0) flatten(condition.any[0]!, true);
      } else {
        condition.any.forEach((c) => flatten(c, false));
      }
    } else wanted.push({ condition, holds });
  };
  when.forEach((c) => flatten(c, true));

  // The act first: goal conditions name goals of the act being played.
  const actOfGoal = (goal: string) => content.acts.find((a) => goalTree(a).some((p) => p.goal.id === goal));
  // The goals of the acts that are over: in a new act, every goal of the acts before it on its path.
  let past = [...(state.pastGoals ?? [])];
  const playing = (act: string) => {
    if (s.act === act) return;
    Object.assign(s, { act, goals: [], addedGoals: [] });
    past = goalsBefore(content, act);
  };
  for (const { condition, holds } of wanted) {
    if ('act' in condition) {
      if (holds) playing(condition.act);
      else if (s.act === condition.act) {
        const other = content.acts.find((a) => a.id !== condition.act);
        if (other) playing(other.id);
      }
    }
  }
  const actNamed = wanted.some(({ condition, holds }) => holds && 'act' in condition);
  for (const { condition, holds } of wanted) {
    if (!actNamed && holds && ('goal' in condition || 'shown' in condition)) {
      const goal = 'goal' in condition ? condition.goal : condition.shown;
      // A goal of an act before the one being played is met there, without going back to it.
      if (goalsBefore(content, s.act).includes(goal)) continue;
      const act = actOfGoal(goal);
      if (act) playing(act.id);
    }
  }

  /** The stat made `to`: a sum of others through its first stat of its own, however deep. */
  const setStat = (id: string, to: number) => {
    let own = id;
    for (let stat = content.stats.find((x) => x.id === own); stat?.sumOf; stat = content.stats.find((x) => x.id === own)) own = stat.sumOf[0]!;
    s.stats[own] = (s.stats[own] ?? 0) + to - statValue(content, s, id);
  };
  const add = (list: string[], id: string) => {
    if (!list.includes(id)) list.push(id);
  };
  const drop = (list: string[], id: string) => {
    const i = list.indexOf(id);
    if (i >= 0) list.splice(i, 1);
  };
  // A musician joins as a `join` would, their raises with them.
  const join = (member: BandMember) => {
    s.band.push(member);
    if (hasMusiciansStat(content)) s.stats[MUSICIANS_STAT] = s.band.length;
    for (const { stat, by } of playsOf(content, member.character, member.instrument)?.raises ?? []) {
      if (stat === MUSICIANS_STAT && hasMusiciansStat(content)) continue;
      s.stats[stat] = (s.stats[stat] ?? 0) + by;
    }
  };
  const inBand = (character: string) => s.band.some((m) => m.character === character);
  // The band starts empty, so a `not inBand` or `not bandHas` holds as long as nobody it rules out joins.
  const keptOut = wanted.flatMap(({ condition, holds }) =>
    !holds && ('inBand' in condition || 'bandHas' in condition) ? [condition] : [],
  );
  /** Each character on each instrument they play, as content lists them, that may join. */
  const musicians = Object.values(content.characters)
    .flatMap((c) => (c.plays ?? []).map((plays): BandMember => ({ character: c.id, instrument: plays.instrument })))
    .filter((member) => !keptOut.some((condition) => bandHolds(content, [member], condition)));
  const playedAct = content.acts.find((a) => a.id === s.act);
  const placed = (goal: string) => (playedAct ? goalTree(playedAct).find((p) => p.goal.id === goal) : undefined);

  for (const { condition, holds } of wanted) {
    if ('has' in condition) {
      if (holds) {
        add(s.inventory.carried, condition.has);
        add(s.inventory.pickedUp, condition.has);
        s.met[condition.has] ??= { how: 'held', room: s.room };
      } else {
        drop(s.inventory.carried, condition.has);
        drop(s.worn!, condition.has);
      }
    } else if ('pickedUp' in condition) {
      if (holds) add(s.inventory.pickedUp, condition.pickedUp);
      else {
        drop(s.inventory.pickedUp, condition.pickedUp);
        drop(s.inventory.carried, condition.pickedUp);
        drop(s.worn!, condition.pickedUp);
      }
    } else if ('wearing' in condition) {
      // Worn, it is carried too.
      if (holds) {
        add(s.inventory.carried, condition.wearing);
        add(s.inventory.pickedUp, condition.wearing);
        s.met[condition.wearing] ??= { how: 'held', room: s.room };
        add(s.worn!, condition.wearing);
      } else drop(s.worn!, condition.wearing);
    } else if ('gathered' in condition) {
      (holds ? add : drop)(s.journey.gathered, condition.gathered);
    } else if ('flag' in condition) {
      const is = condition.is ?? true;
      if (holds) s.flags[condition.flag] = is;
      else if (s.flags[condition.flag] === is) {
        if (typeof is === 'boolean') s.flags[condition.flag] = !is;
        else delete s.flags[condition.flag];
      }
    } else if ('stat' in condition) {
      const now = statValue(content, s, condition.stat);
      const atLeast = statAmount(content, s, condition.atLeast);
      if (holds && now < atLeast) setStat(condition.stat, atLeast);
      else if (!holds && now >= atLeast) setStat(condition.stat, atLeast - 1);
    } else if ('highest' in condition) {
      // With `tie: 'first'` (default) an earlier-listed stat wins a tie; with `tie: 'recent'` beat strictly so stamps can't overturn it.
      const { among, tie } = condition;
      const at = among.indexOf(condition.highest);
      const value = (id: string) => statValue(content, s, id);
      if (holds) {
        const top = Math.max(
          ...among.map((id, i) => (id === condition.highest ? -Infinity : value(id) + (tie === 'recent' || i < at ? 1 : 0))),
        );
        if (value(condition.highest) < top) setStat(condition.highest, top);
      } else if (highestOf(content, s, among, tie) === condition.highest) {
        const rival = among.find((id) => id !== condition.highest)!;
        setStat(rival, value(condition.highest) + (tie === 'recent' || among.indexOf(rival) >= at ? 1 : 0));
      }
    } else if ('goal' in condition) {
      // A goal of the act being played, or of one that is over.
      const over = !placed(condition.goal) && goalsBefore(content, s.act).includes(condition.goal);
      (holds ? add : drop)(over ? past : s.goals, condition.goal);
    } else if ('shown' in condition) {
      const goal = placed(condition.shown);
      if (holds) {
        // Shown: it and every hidden goal above it added, as an addGoal adds them; one of an act that is over, reached.
        for (const g of goal ? [...goal.above, goal.goal] : []) if (g.hidden) add(s.addedGoals, g.id);
        if (!goal && goalsBefore(content, s.act).includes(condition.shown)) add(past, condition.shown);
      } else {
        drop(s.goals, condition.shown);
        drop(s.addedGoals, condition.shown);
        drop(past, condition.shown);
      }
    } else if ('visited' in condition) {
      (holds ? add : drop)(s.visited, condition.visited);
    } else if ('known' in condition) {
      (holds ? add : drop)(s.known!, condition.known);
    } else if ('talked' in condition) {
      if (holds) {
        const was = Object.hasOwn(s.met, condition.talked) ? s.met[condition.talked] : undefined;
        s.met[condition.talked] = { how: 'talked', room: was?.room ?? s.room, parted: true };
        s.stamps = withStamp(s.stamps, 'talked', condition.talked, {
          step: s.steps,
          ...(s.week ? { week: s.week } : {}),
          ...(s.day ? { day: s.day } : {}),
        });
      } else if (Object.hasOwn(s.met, condition.talked) && s.met[condition.talked]!.how === 'talked') {
        delete s.met[condition.talked];
      }
    } else if ('named' in condition) {
      const named = s.named ?? [];
      if (holds && !named.includes(condition.named)) s.named = [...named, condition.named];
      else if (!holds && named.includes(condition.named)) s.named = named.filter((id) => id !== condition.named);
    } else if ('week' in condition) {
      const { atLeast = 0, atMost } = condition.week;
      if (holds) {
        const current = s.week ?? 0;
        let next = Math.max(current, atLeast);
        if (atMost !== undefined && next > atMost) next = atMost;
        s.week = next;
      } else if (atLeast > 0 && (s.week ?? 0) >= atLeast) {
        s.week = atLeast - 1;
      } else if (atMost !== undefined && (s.week ?? 0) <= atMost) {
        s.week = atMost + 1;
      }
    } else if ('bandNamed' in condition) {
      if (holds) s.bandName ??= 'The Alley Cats';
      else delete s.bandName;
    } else if ('songs' in condition) {
      const { atLeast = 0, atMost } = condition.songs;
      if (holds) {
        let next = Math.max(s.songsWritten, atLeast);
        if (atMost !== undefined && next > atMost) next = atMost;
        s.songsWritten = next;
      } else if (atLeast > 0 && s.songsWritten >= atLeast) {
        s.songsWritten = atLeast - 1;
      } else if (atMost !== undefined && s.songsWritten <= atMost) {
        s.songsWritten = atMost + 1;
      }
    } else if ('day' in condition) {
      const { atLeast = 0, atMost } = condition.day;
      if (holds) {
        const current = s.day ?? 0;
        let next = Math.max(current, atLeast);
        if (atMost !== undefined && next > atMost) next = atMost;
        s.day = next;
      } else if (atLeast > 0 && (s.day ?? 0) >= atLeast) {
        s.day = atLeast - 1;
      } else if (atMost !== undefined && (s.day ?? 0) <= atMost) {
        s.day = atMost + 1;
      }
    } else if ('showNight' in condition) {
      const weeks = content.weeks;
      if (weeks) {
        if (holds) {
          if ('act' in weeks.from) playing(weeks.from.act);
          else s.flags[weeks.from.flag] = true;
          if (weeks.until && 'flag' in weeks.until && s.flags[weeks.until.flag] === true) {
            s.flags[weeks.until.flag] = false;
          }
          if ((s.week ?? 0) <= 0) s.week = 1;
          if (weeks.unit === 'days') {
            const start = s.weekStartDay ?? (s.day ?? 1);
            s.weekStartDay = start;
            s.day = Math.max(s.day ?? 0, start + weeks.actions);
          } else {
            const start = s.weekStartStep ?? s.steps;
            s.weekStartStep = start;
            s.steps = Math.max(s.steps, start + weeks.actions);
          }
        } else if (isShowNight(content, s)) {
          if (weeks.unit === 'days') s.weekStartDay = s.day ?? 0;
          else s.weekStartStep = s.steps;
        }
      }
    } else if ('dayOver' in condition) {
      if (holds) s.dayPending = 'end';
      else if (isDayOver(s)) delete s.dayPending;
    } else if ('ago' in condition) {
      const { ago, steps, of } = condition;
      if (holds) {
        if (of === undefined) {
          if (s.steps < steps) s.steps = steps;
        } else if (of === 'week') {
          if ((s.week ?? 0) < steps) s.week = steps;
        } else if (of === 'day') {
          if ((s.day ?? 0) < steps) s.day = steps;
        } else {
          if (statValue(content, s, of) < steps) setStat(of, steps);
        }
        const zeroStamp = {
          step: 0,
          week: 0,
          day: 0,
          ...(of !== undefined && of !== 'week' && of !== 'day' && { stats: { [of]: 0 } }),
        };
        if ('flag' in ago) {
          s.flags[ago.flag] ??= true;
          s.stamps = withStamp(s.stamps, 'flags', ago.flag, zeroStamp);
        } else if ('talked' in ago) {
          const was = Object.hasOwn(s.met, ago.talked) ? s.met[ago.talked] : undefined;
          s.met[ago.talked] = { how: 'talked', room: was?.room ?? s.room, parted: true };
          s.stamps = withStamp(s.stamps, 'talked', ago.talked, zeroStamp);
        } else if ('shown' in ago) {
          s.stamps = withStamp(s.stamps, 'shown', ago.shown, zeroStamp);
        }
      }
    }
    // `act` is met above, the band below; `world` holds only in an item's onUse, never in a cutscene's `when`.
  }

  // The band after the rest, whatever order its conditions are written in: the musicians named first, each on an
  // instrument another condition asks for if they play one, then those for the instruments, then enough for its size.
  // It starts empty and nobody joins who isn't needed, so a band too big for an atMost can't be made smaller.
  const needed = wanted
    .flatMap(({ condition, holds }) => (holds && ('inBand' in condition || 'bandHas' in condition) ? [condition] : []))
    .sort((a, b) => Number('bandHas' in a) - Number('bandHas' in b));
  for (const condition of needed) {
    if (bandHolds(content, s.band, condition)) continue;
    const fits = musicians.filter((m) => !inBand(m.character) && bandHolds(content, [m], condition));
    const unmet = needed.filter((c) => c !== condition && !bandHolds(content, s.band, c));
    const found = fits.find((m) => unmet.some((c) => bandHolds(content, [m], c))) ?? fits[0];
    if (found) join(found);
  }
  let fewest = 0;
  for (const { condition, holds } of wanted) {
    if (!('bandSize' in condition)) continue;
    const { atLeast = 0, atMost } = condition.bandSize;
    if (holds) fewest = Math.max(fewest, atLeast);
    else if (atLeast === 0 && atMost !== undefined) fewest = Math.max(fewest, atMost + 1);
  }
  for (const member of musicians) {
    if (s.band.length >= fewest) break;
    if (!inBand(member.character)) join(member);
  }
  if (past.length > 0) s.pastGoals = past;
  else delete s.pastGoals;
  if (s.worn!.length === 0) delete s.worn;

  // A place on a ranking, after the band and stats that the other entries' scores may follow: the
  // entry's score stat raised just past the entry in that place (a tie goes to the entry listed
  // first, so one more is enough). An entry with a fixed score is left as it is, and so is a `not`.
  for (const { condition, holds } of wanted) {
    if (!('rank' in condition) || !holds) continue;
    const ranking = Object.hasOwn(content.rankings, condition.rank) ? content.rankings[condition.rank] : undefined;
    const row = ranking?.entries.find((e) => e.id === condition.entry)?.score.find(({ when }) => allHold(content, s, when));
    if (!ranking || !row || typeof row.value === 'number') continue;
    const { stat, plus = 0 } = row.value;
    // Other entries' scores may follow the same stat (a rival a step ahead): raised again until placed.
    for (let tries = 0; tries < ranking.entries.length; tries++) {
      const place = placeOf(content, s, ranking, (e) => e.id === condition.entry);
      if (place !== undefined && place <= condition.atMost) break;
      const beat = rankOf(content, s, ranking).filter((p) => p.entry.id !== condition.entry)[condition.atMost - 1];
      if (!beat) break;
      setStat(stat, beat.score + 1 - plus);
    }
  }
  return s;
}
