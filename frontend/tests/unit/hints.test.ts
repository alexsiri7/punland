import { describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { readContent, SUPPORTED_SCHEMA } from '../../src/content';
import {
  fromSave,
  gameFacts,
  hintAskPrompt,
  hintPlanLines,
  isSaveGame,
  matchedHintTopics,
  newGame,
  toSave,
  unlockedHints,
  type DialogueTurn,
  type GameFacts,
  type GameState,
} from '../../src/domain';
import { createDialoguePanel, type DialogueBackend } from '../../src/presentation/ui/dialogue';
import { apply, offers } from '../../src/rules';
import { edited, files } from './fixtures/content';

// Dialogue spec, "Hints" (#553, schema 1.55):
// - Goal.hints? and Deal.hints?: [{ after: { steps?, asks? }, text }]
// - Character.givesHints?: true
// - steps counts story steps since the goal/deal appeared; asks counts asks to any hint-giver
// - Prompt plan tells hint-givers "If he seems stuck on <goal>, you may say: <text>"
// - Offline face offers "Any ideas about <goal>?" giving the highest unlocked step
// - Non-hint-givers never get hints

function hintsContent() {
  return edited({
    acts: (actsJson) => {
      actsJson.acts[0].goals = [
        {
          id: 'guitar',
          name: 'Fix the guitar',
          hints: [
            { after: { steps: 5 }, text: 'Folk on the High Street mend broken instruments.' },
            { after: { asks: 2 }, text: 'Bring the String to Mr P. Ano at the music shop.' },
          ],
        },
        {
          id: 'job',
          name: 'Get a job',
          hidden: true,
          hints: [{ after: { steps: 3, asks: 1 }, text: 'Look for someone who runs a busy kitchen.' }],
        },
      ];
    },
    characters: (charsJson) => {
      const chars = charsJson.characters as any[];
      chars[0].givesHints = true; // bartender
      chars.push({
        id: 'starchy',
        name: 'Starchy',
        model: 'character/busker',
        givesHints: true,
      });
      // busker (chars[1]) is NOT a hint-giver, and owns a deal with hints.
      chars[1].deals = [
        {
          id: 'vouch',
          asks: 'proof you belong in town',
          reveal: {
            effects: [{ say: 'Prove you belong in town.' }],
            line: 'Prove you belong in town.',
          },
          requires: [{ has: 'flyer' }],
          notYet: [{ text: 'Nothing to show yet.' }],
          judge: 'engine',
          show: ['flyer'],
          gives: {
            effects: [{ changeStat: 'fame', by: 5 }],
            line: 'Fine, I will vouch for you.',
          },
          hints: [
            { after: { steps: 4 }, text: 'Folk around town hand out local leaflets.' },
            { after: { asks: 2 }, text: 'Show him the Flyer from the street.' },
          ],
        },
      ];
    },
  });
}

describe('hint ladders (schema 1.55, #553)', () => {
  it('supports schema 1.55 in SUPPORTED_SCHEMA', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(55);
  });

  it('validates Goal.hints, Deal.hints, and Character.givesHints', () => {
    const copy = structuredClone(files);
    copy['content/acts.json'].acts[0].goals[0].hints = [
      { after: { steps: 5 }, text: 'Something strong and flexible might work.' },
      { after: { asks: 2 }, text: 'Take the String to the shop.' },
    ];
    copy['content/characters.json'].characters[0].givesHints = true;
    copy['content/characters.json'].characters[1].deals = [
      {
        id: 'demo',
        asks: 'a good tune',
        judge: 'model',
        say: 'Hear my tune.',
        gives: { effects: [], line: 'Nice tune.' },
        hints: [{ after: { steps: 2 }, text: 'Try humming near the bar.' }],
      },
    ];
    const valid = readContent(copy);
    expect(valid.issues).toEqual([]);
    expect(valid.warnings).toEqual([]);

    // Item name in a non-final step is a lint for Annie, not an engine validator error.
    const namedItem = structuredClone(copy);
    namedItem['content/acts.json'].acts[0].goals[0].hints[0].text = 'Try using the String first.';
    expect(readContent(namedItem).issues).toEqual([]);

    // Digits in hint text produce a warning (not an error).
    const withDigits = structuredClone(copy);
    withDigits['content/acts.json'].acts[0].goals[0].hints[0].text = 'Wait 5 actions and try again.';
    const digitRes = readContent(withDigits);
    expect(digitRes.issues).toEqual([]);
    expect(digitRes.warnings.some((w) => w.message.includes('digits'))).toBe(true);

    // Invalid `after` (empty, negative, unknown key) and non-boolean `givesHints` are refused.
    const bad = structuredClone(copy);
    bad['content/acts.json'].acts[0].goals[0].hints = [
      { after: {}, text: 'Missing threshold.' },
      { after: { steps: -1 }, text: 'Negative steps.' },
      { after: { minutes: 5 }, text: 'Play time is forbidden.' },
    ];
    bad['content/characters.json'].characters[0].givesHints = 'yes';
    const badRes = readContent(bad);
    expect(badRes.content).toBeNull();
    expect(badRes.issues.some((i) => i.message.includes('steps, asks or both'))).toBe(true);
    expect(badRes.issues.some((i) => i.message.includes('whole number, 0 or more'))).toBe(true);
    expect(badRes.issues.some((i) => i.message.includes('"steps" or "asks"'))).toBe(true);
    expect(badRes.issues.some((i) => i.field.includes('givesHints'))).toBe(true);
  });

  it('unlocks step 1 after 5 actions and step 2 after 2 asks for hint-givers, never for non-hint-givers', () => {
    const content = hintsContent();
    const base: GameState = { ...newGame(content), room: 'pub', steps: 4 };

    // Before 5 steps and 0 asks: nothing unlocked yet.
    expect(unlockedHints(content, base, 'bartender')).toEqual([]);
    expect(hintPlanLines(content, base, 'bartender')).toEqual([]);

    // At 5 story steps since shown (shown at step 0): step 1 reaches the bartender's plan.
    const at5: GameState = { ...base, steps: 5 };
    expect(hintPlanLines(content, at5, 'bartender')).toEqual([
      'If he seems stuck on Fix the guitar, you may say: Folk on the High Street mend broken instruments.',
    ]);
    // Non-hint-givers NEVER get hints.
    expect(unlockedHints(content, at5, 'busker')).toEqual([]);
    expect(hintPlanLines(content, at5, 'busker')).toEqual([]);

    // After 2 asks: step 2 (the highest unlocked step) replaces step 1.
    const at2Asks: GameState = { ...at5, hintAsks: { guitar: 2 } };
    expect(hintPlanLines(content, at2Asks, 'bartender')).toEqual([
      'If he seems stuck on Fix the guitar, you may say: Bring the String to Mr P. Ano at the music shop.',
    ]);
    expect(hintPlanLines(content, at2Asks, 'busker')).toEqual([]);

    // Once the goal is reached, its hint disappears.
    const reached: GameState = { ...at2Asks, goals: ['guitar'] };
    expect(unlockedHints(content, reached, 'bartender')).toEqual([]);
  });

  it('gives the first step on the first ask however long the goal has been open, then one more each ask', () => {
    const content = edited({
      acts: (actsJson) => {
        actsJson.acts[0].goals = [
          {
            id: 'guitar',
            name: 'Fix the guitar',
            hints: [
              { after: { steps: 3, asks: 1 }, text: 'vague' },
              { after: { steps: 6, asks: 2 }, text: 'warmer' },
              { after: { steps: 9, asks: 3 }, text: 'the answer' },
            ],
          },
        ];
      },
      characters: (charsJson) => {
        charsJson.characters[0].givesHints = true;
      },
    });
    let state: GameState = { ...newGame(content), room: 'pub', steps: 40, talking: 'bartender' };
    expect(unlockedHints(content, state, 'bartender')[0]?.text).toBe('vague');
    const heard: string[] = [];
    for (let ask = 0; ask < 4; ask++) {
      const next = apply(content, state, { type: 'offer', character: 'bartender', hint: 'guitar' });
      heard.push(...next.events.flatMap((e) => (e.type === 'said' ? [e.line] : [])));
      state = next.state;
    }
    expect(heard).toEqual(['vague', 'warmer', 'the answer', 'the answer']);
  });

  it('counts story steps since a hidden goal was shown and supports OR between steps and asks', () => {
    const content = hintsContent();
    // Hidden goal `job` is not shown yet: no hint even at 10 steps.
    const hiddenState: GameState = { ...newGame(content), steps: 10 };
    expect(unlockedHints(content, hiddenState, 'bartender').some((h) => h.id === 'job')).toBe(false);

    // Shown at step 10: at step 12 (2 elapsed < 3), not unlocked; at step 13 (3 elapsed), unlocked.
    const shownAt10: GameState = {
      ...hiddenState,
      addedGoals: ['job'],
      stamps: { shown: { job: { step: 10 } } },
      steps: 12,
    };
    expect(unlockedHints(content, shownAt10, 'bartender').some((h) => h.id === 'job')).toBe(false);
    expect(unlockedHints(content, { ...shownAt10, steps: 13 }, 'bartender').some((h) => h.id === 'job')).toBe(true);

    // Or 1 ask unlocks it even before 3 elapsed steps.
    const askedOnce: GameState = { ...shownAt10, hintAsks: { job: 1 } };
    expect(unlockedHints(content, askedOnce, 'bartender').some((h) => h.id === 'job')).toBe(true);
  });

  it('unlocks deal hints only while stated or ready, tracking steps since stated', () => {
    const content = hintsContent();
    const base: GameState = { ...newGame(content), steps: 10 };

    // Deal is unrevealed: no hint yet.
    expect(unlockedHints(content, base, 'bartender').some((h) => h.id === 'busker/vouch')).toBe(false);

    // Deal revealed at step 10 -> stated: elapsed = 0 (< 4), still locked.
    const revealed: GameState = {
      ...base,
      stated: ['busker/vouch'],
      stamps: { stated: { 'busker/vouch': { step: 10 } } },
    };
    expect(unlockedHints(content, revealed, 'bartender').some((h) => h.id === 'busker/vouch')).toBe(false);

    // 4 steps later (step 14): step 1 unlocks for the bartender (even though busker owns the deal).
    const later = { ...revealed, steps: 14 };
    expect(hintPlanLines(content, later, 'bartender')).toContain(
      'If he seems stuck on proof you belong in town, you may say: Folk around town hand out local leaflets.',
    );
    expect(hintPlanLines(content, later, 'busker')).toEqual([]);

    // 2 asks: step 2 unlocks.
    const askedTwice = { ...later, hintAsks: { 'busker/vouch': 2 } };
    expect(hintPlanLines(content, askedTwice, 'bartender')).toContain(
      'If he seems stuck on proof you belong in town, you may say: Show him the Flyer from the street.',
    );

    // Once the deal is done (fired), its hint disappears.
    const done = { ...askedTwice, fired: ['busker/vouch'] };
    expect(unlockedHints(content, done, 'bartender').some((h) => h.id === 'busker/vouch')).toBe(false);
  });

  it('counts asks across hint-givers, ignores non-hint-givers, and persists hintAsks in saves (old saves load with 0)', () => {
    const content = hintsContent();
    let state: GameState = { ...newGame(content), talking: 'bartender' };

    // Ask bartender once.
    const r1 = apply(content, state, { type: 'askHint', character: 'bartender', target: 'guitar' });
    state = r1.state;
    expect(state.hintAsks).toEqual({ guitar: 1 });
    expect(r1.events).toContainEqual({ type: 'saved' });

    // Ask busker (non-hint-giver): ignored.
    const rIgnored = apply(content, { ...state, talking: 'busker' }, { type: 'askHint', character: 'busker', target: 'guitar' });
    expect(rIgnored.state.hintAsks).toEqual({ guitar: 1 });
    expect(rIgnored.events).toEqual([]);

    // Ask another hint-giver (Starchy): accumulates to 2.
    const r2 = apply(content, { ...state, talking: 'starchy' }, { type: 'askHint', character: 'starchy', target: 'guitar' });
    state = r2.state;
    expect(state.hintAsks).toEqual({ guitar: 2 });

    // Save round-trip preserves hintAsks and stamps.stated.
    const withStated: GameState = {
      ...state,
      stamps: { stated: { 'busker/vouch': { step: 7 } } },
    };
    const save = { ...toSave(withStated, content), savedAt: '2026-12-08T00:00:00Z' };
    expect(isSaveGame(save)).toBe(true);
    expect(save.hintAsks).toEqual({ guitar: 2 });
    const restored = fromSave(save, content);
    expect(restored.hintAsks).toEqual({ guitar: 2 });
    expect(restored.stamps?.stated?.['busker/vouch']?.step).toBe(7);

    // GameFacts sends hint_asks and stamps.stated.
    const facts = gameFacts(content, restored);
    expect(facts.hint_asks).toEqual({ guitar: 2 });
    expect(facts.stamps?.stated?.['busker/vouch']?.step).toBe(7);

    // Old save without hintAsks loads cleanly with zero asks.
    const oldSave = { version: 1 as const, room: 'street', savedAt: '2026-01-01T00:00:00Z' };
    expect(isSaveGame(oldSave)).toBe(true);
    const oldState = fromSave(oldSave, content);
    expect(oldState.hintAsks).toBeUndefined();
    expect(unlockedHints(content, oldState, 'bartender')).toEqual([]);
  });

  it('offers "Any ideas about <goal>?" offline and advances asks when picked', () => {
    const content = hintsContent();
    const lockedState: GameState = { ...newGame(content), room: 'pub', steps: 2, talking: 'bartender' };
    expect(offers(content, lockedState, 'bartender').some((o) => o.kind === 'hint')).toBe(false);

    // After 5 steps, step 1 is unlocked: bartender offers the offline hint face; busker does not.
    const unlockedState: GameState = { ...lockedState, steps: 5 };
    const bartenderOffers = offers(content, unlockedState, 'bartender');
    expect(bartenderOffers).toContainEqual({
      kind: 'hint',
      target: 'guitar',
      text: hintAskPrompt('Fix the guitar'),
    });
    expect(hintAskPrompt('Fix the guitar')).toBe('Any ideas about Fix the guitar?');
    expect(offers(content, { ...unlockedState, talking: 'busker' }, 'busker').some((o) => o.kind === 'hint')).toBe(
      false,
    );

    // 1st offline pick: asks becomes 1 -> bartender says step 1.
    const first = apply(content, unlockedState, { type: 'offer', character: 'bartender', hint: 'guitar' });
    expect(first.state.hintAsks).toEqual({ guitar: 1 });
    // A hint is only advice: the conversation goes on.
    expect(first.state.talking).toBe('bartender');
    expect(first.events).toContainEqual({
      type: 'said',
      by: 'bartender',
      line: 'Folk on the High Street mend broken instruments.',
    });

    // 2nd offline pick: asks becomes 2 -> bartender says step 2.
    const second = apply(
      content,
      first.state,
      { type: 'offer', character: 'bartender', hint: 'guitar' },
    );
    expect(second.state.hintAsks).toEqual({ guitar: 2 });
    expect(second.events).toContainEqual({
      type: 'said',
      by: 'bartender',
      line: 'Bring the String to Mr P. Ano at the music shop.',
    });
  });

  it('wires online ask counting and offline hint picking through the dialogue panel', async () => {
    const content = hintsContent();
    expect(matchedHintTopics(content, newGame(content), 'Ask about: Fix the guitar')).toEqual(['guitar']);
    expect(matchedHintTopics(content, newGame(content), 'Nice weather today.')).toEqual([]);

    const sentFacts: GameFacts[] = [];
    const resolvers: ((turn: DialogueTurn | null) => void)[] = [];
    const backend: DialogueBackend = {
      turn: (_character, _reply, _carrying, facts) => {
        if (facts) sentFacts.push(facts);
        return new Promise((resolve) => resolvers.push(resolve));
      },
    };

    const talkContent = edited({
      acts: (actsJson) => {
        actsJson.acts[0].goals[0].hints = [
          { after: { steps: 5 }, text: 'Step one hint.' },
          { after: { asks: 2 }, text: 'Step two hint.' },
        ];
      },
      characters: (charsJson) => {
        charsJson.characters[0].givesHints = true;
      },
    });
    const pub = talkContent.rooms.pub!;
    const spot = pub.hotspots.find((h) => 'entity' in h.target && h.target.entity === 'bartender')!;
    const sessionAtSpot = new GameSession(
      talkContent,
      { ...newGame(talkContent), room: 'pub', at: { ...spot.walkTo }, steps: 5 },
      { save: async () => {} },
    );
    sentFacts.length = 0;
    resolvers.length = 0;
    const panel3 = createDialoguePanel(document, sessionAtSpot, backend, { left: () => {} });
    document.body.append(panel3.element);
    try {
      sessionAtSpot.dispatch({ type: 'activate', hotspot: spot.id });
      sessionAtSpot.dispatch({ type: 'tick', dtMs: 5000 });
      // Opening turn answered online.
      resolvers.shift()!({
        line: '',
        options: [
          { text: 'Ask about: Fix the guitar' },
          { text: 'How is business?' },
          { text: 'Just looking.' },
        ],
        ended: false,
      });
      await Promise.resolve();
      await Promise.resolve();

      // Click "Ask about: Fix the guitar" twice: each turn immediately sends updated hint_asks.
      const opt1 = panel3.element.querySelector<HTMLButtonElement>('.dialogue-options button')!;
      opt1.click();
      expect(sessionAtSpot.state.hintAsks).toEqual({ guitar: 1 });
      expect(sentFacts.at(-1)?.hint_asks).toEqual({ guitar: 1 });
      resolvers.shift()!({
        line: 'Good question.',
        options: [{ text: 'Ask about: Fix the guitar' }, { text: 'Okay.' }, { text: 'Bye.' }],
        ended: false,
      });
      await Promise.resolve();
      await Promise.resolve();

      panel3.element.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      expect(sessionAtSpot.state.hintAsks).toEqual({ guitar: 2 });
      expect(sentFacts.at(-1)?.hint_asks).toEqual({ guitar: 2 });

      // Now simulate AI unavailable on that reply: panel offers "Any ideas about Fix the guitar?".
      resolvers.shift()!({
        line: 'Busy night.',
        options: [],
        ended: true,
        reason: 'unavailable',
      });
      await Promise.resolve();
      await Promise.resolve();

      const hintBtn = [...panel3.element.querySelectorAll<HTMLButtonElement>('.dialogue-options button')].find((b) =>
        b.textContent?.includes('Any ideas about Fix the guitar?'),
      );
      expect(hintBtn).toBeDefined();
      hintBtn!.click();
      expect(sessionAtSpot.state.saying).toEqual({ by: 'bartender', line: 'Step two hint.' });
      expect(sessionAtSpot.state.hintAsks).toEqual({ guitar: 3 });
      expect(sessionAtSpot.state.talking).toBe('bartender');
      expect(panel3.element.querySelector('.dialogue-options button')).not.toBeNull();
    } finally {
      panel3.element.remove();
    }
  });
});
