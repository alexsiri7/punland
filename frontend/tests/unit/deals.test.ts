import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadBundle } from '../../src/app/games';
import { readContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import {
  conditionId,
  type Content,
  type Deal,
  dealFacts,
  dealNotYet,
  dealState,
  fromSave,
  gameFacts,
  type GameState,
  isSaveGame,
  newGame,
  settled,
  toSave,
  weekActionsLeft,
} from '../../src/domain';
import { createDialoguePanel } from '../../src/presentation/ui/dialogue';
import { apply, helpsWith, offers } from '../../src/rules';
import { BackendDialogue } from '../../src/services/dialogue';
import { fakeFetch, lighthouse, MANIFEST_URL, SITE } from './fixtures/bundle';
import { files } from './fixtures/content';

// Dialogue spec: "Deals" (#545), "Deals in play" (#546), "Deals with a choice" (#552),
// and "The game checks a trigger" (#536, up to 3 fires per reply in order).

type Json = Record<string, any>;

/**
 * Study §4 Option C fixture: Russell Caw's `vouch` deal (engine-judged, reveal + show),
 * the Mayor's `rosette` deal (model-judged, say), a bartender `milk` deal (repeat: true),
 * a `hire` deal (engine-judged, requires-only), and Elvis Parsley's RECRUIT `join` deal
 * (`choose: { from: 'plays' }`, `repeat: true`, re-recruitable after leaving the band).
 */
function dealsFiles(edit?: (json: Json) => void): Json {
  const json: Json = structuredClone(files);
  json['content/items.json'] = {
    start: ['guitar'],
    items: {
      ...json['content/items.json'].items,
      'mayors-approval': { name: "Mayor's approval", noUse: 'Not for that.' },
      'mayors-rosette': { name: "Mayor's rosette", noUse: 'Not for that.' },
      'glass-of-milk': { name: 'Glass of milk', noUse: 'Cold milk.' },
    },
  };
  json['content/instruments.json'] = {
    instruments: [
      { id: 'guitar', name: 'Guitar' },
      { id: 'bass', name: 'Bass' },
      { id: 'vocals', name: 'Vocals' },
    ],
  };
  json['content/acts.json'] = {
    acts: [
      {
        id: 'one',
        name: 'Act One',
        goals: [
          { id: 'meet-crows', name: 'Meet the crows' },
          { id: 'hired', name: 'Get a job in town' },
          { id: 'lives-here', name: 'Prove to Russell I live here', hidden: true },
          { id: 'get-approval', name: 'Get approval from someone in charge', hidden: true },
          { id: 'get-job', name: 'Find honest work', hidden: true },
          { id: 'rosette-goal', name: 'Win over the Mayor' },
        ],
        next: [{ act: 'two' }],
      },
      {
        id: 'two',
        name: 'Act Two',
        goals: [{ id: 'gig', name: 'Play a gig' }],
      },
    ],
  };
  json['content/characters.json'] = {
    protagonist: { model: 'character/protagonist' },
    characters: [
      {
        id: 'third-crow',
        name: 'Russell Caw',
        model: 'character/third-crow',
        deals: [
          {
            id: 'crows-rules',
            reaches: 'meet-crows',
            when: [{ act: 'one' }],
            asks: 'to hear how the stage works round here',
            reveal: {
              effects: [{ reachGoal: 'meet-crows' }],
              line: 'All three crows must agree before anyone plays here.',
            },
            judge: 'model',
            say: 'Tell me the rules.',
            gives: { effects: [{ reachGoal: 'meet-crows' }], line: 'Three yeses, kid.' },
            done: 'You explained the stage rules.',
          },
          {
            id: 'vouch',
            reaches: 'lives-here',
            when: [{ act: 'one' }],
            asks: 'proof you live here: someone in charge on your side, and honest work in town',
            reveal: {
              effects: [{ addGoal: 'lives-here' }, { addGoal: 'get-approval' }, { addGoal: 'get-job' }],
              line: "Bring proof someone in charge backs you, and honest work in town. Then we'll talk.",
            },
            requires: [
              { any: [{ has: 'mayors-approval' }, { has: 'mayors-rosette' }] },
              { goal: 'hired' },
            ],
            notYet: [
              { when: [{ not: { goal: 'hired' } }], text: 'No honest work yet: no vouching.' },
              { text: 'You still need proof someone in charge backs you.' },
            ],
            judge: 'engine',
            show: ['mayors-approval', 'mayors-rosette'],
            gives: {
              effects: [{ reachGoal: 'lives-here' }],
              line: "The seal of office, and honest work behind our bar? Fine. I'll vouch for you.",
            },
            done: "You vouched for him: he's a Punlander.",
          },
        ],
      },
      {
        id: 'mayor',
        name: 'The Mayor',
        model: 'character/mayor',
        deals: [
          {
            id: 'rosette',
            reaches: 'rosette-goal',
            when: [{ act: 'one' }],
            asks: 'to know you mean to stay in Punland for good, not just pass through',
            judge: 'model',
            say: "I'm staying in Punland for good.",
            gives: {
              effects: [{ give: 'mayors-rosette' }, { reachGoal: 'rosette-goal' }],
              line: 'Then wear my rosette with pride, young cat.',
            },
            done: 'You gave the cat your rosette.',
          },
        ],
      },
      {
        id: 'bartender',
        name: 'Bartender',
        model: 'character/bartender',
        deals: [
          {
            id: 'hire',
            reaches: 'hired',
            when: [{ act: 'one' }],
            asks: 'the pub chores done first',
            requires: [{ flag: 'chores-done' }],
            notYet: [{ text: 'Finish the pub chores first.' }],
            judge: 'engine',
            gives: {
              effects: [{ reachGoal: 'hired' }],
              line: "Good work, kid. You're hired.",
            },
            done: 'You hired the cat.',
          },
          {
            id: 'milk',
            asks: 'a polite word for something cold to lap',
            judge: 'model',
            say: 'Could I have a glass of milk?',
            repeat: true,
            gives: {
              effects: [{ give: 'glass-of-milk' }, { changeStat: 'fame', by: 1 }],
              line: 'One cold glass, on the house.',
            },
          },
        ],
      },
      {
        id: 'elvis',
        name: 'Elvis Parsley',
        model: 'character/elvis-parsley',
        plays: [
          { instrument: 'guitar', skill: 4, raises: [{ stat: 'fame', by: 5 }] },
          { instrument: 'bass', skill: 3, raises: [{ stat: 'skill', by: 2 }] },
          { instrument: 'vocals', skill: 5, raises: [{ stat: 'fame', by: 8 }] },
        ],
        deals: [
          {
            id: 'join',
            asks: 'a real name on the High Street before joining a band',
            requires: [{ stat: 'fame', atLeast: 400 }, { not: { inBand: 'elvis' } }],
            notYet: [{ text: 'Come back when folk on the High Street know your name.' }],
            judge: 'model',
            say: 'Join my band!',
            choose: { from: 'plays' },
            repeat: true,
            gives: {
              effects: [{ join: 'elvis', as: '$choice' }],
              line: 'All right, kid — count me in!',
            },
            done: "You're already in the cat's band.",
          },
        ],
      },
      { id: 'busker', name: 'Busker', model: 'character/busker' },
    ],
  };
  json['content/rooms/pub.json'].hotspots = [
    ...json['content/rooms/pub.json'].hotspots.filter((h: Json) => h.id !== 'busker'),
    {
      id: 'third-crow',
      name: 'Russell Caw',
      verb: 'Talk to',
      target: { entity: 'third-crow', at: { x: 400, y: 520 } },
      walkTo: { x: 400, y: 550 },
      interactions: [{ verb: 'talk', effects: [{ talk: 'third-crow' }] }],
    },
    {
      id: 'mayor',
      name: 'The Mayor',
      verb: 'Talk to',
      target: { entity: 'mayor', at: { x: 520, y: 520 } },
      walkTo: { x: 520, y: 550 },
      interactions: [{ verb: 'talk', effects: [{ talk: 'mayor' }] }],
    },
    {
      id: 'elvis',
      name: 'Elvis Parsley',
      verb: 'Talk to',
      target: { entity: 'elvis', at: { x: 600, y: 520 } },
      walkTo: { x: 600, y: 550 },
      interactions: [{ verb: 'talk', effects: [{ talk: 'elvis' }] }],
    },
  ];
  edit?.(json);
  return json;
}

function loadDeals(edit?: (json: Json) => void): Content {
  const result = readContent(dealsFiles(edit));
  if (!result.content) throw new Error(result.issues.map((i) => `${i.file} ${i.field}: ${i.message}`).join('\n'));
  return result.content;
}

function dealOf(content: Content, character: string, id: string): Deal {
  const deal = content.characters[character]?.deals?.find((d) => d.id === id);
  if (!deal) throw new Error(`missing deal ${character}/${id}`);
  return deal;
}

function stateAt(content: Content, change: Partial<GameState> = {}): GameState {
  return { ...newGame(content), room: 'pub', at: { x: 400, y: 550 }, ...change };
}

describe('schema 1.47 and bundle loading', () => {
  it('supports schema 1.47+', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(47);
  });

  it('loads a schema 1.47 bundle where deals live once in content/characters.json (no sheet duplication)', async () => {
    const bundle = lighthouse((json) => {
      json['content/characters.json'].characters = [
        {
          id: 'keeper',
          name: 'Keeper',
          model: 'character/protagonist',
          deals: [
            {
              id: 'light-up',
              reaches: 'light',
              asks: 'something bright to carry up the stairs',
              judge: 'engine',
              show: ['lamp'],
              gives: { effects: [{ reachGoal: 'light' }], line: 'That will guide the boats.' },
              done: 'The lantern is lit.',
            },
          ],
        },
      ];
      json['characters/keeper.json'] = {
        name: 'Keeper',
        sheet: 'You keep the lighthouse.',
        canned: 'Bring a light.',
      };
    }, '1.47');
    const loaded = await loadBundle(new URL(MANIFEST_URL), new URL(SITE), fakeFetch(bundle));
    expect('game' in loaded).toBe(true);
    if ('game' in loaded) {
      expect(loaded.game.content.characters.keeper?.deals?.[0]?.id).toBe('light-up');
    }
  });
});

describe('dealState state table (#545, third crow vouch)', () => {
  const content = loadDeals();
  const vouch = dealOf(content, 'third-crow', 'vouch');

  it.each<[string, Partial<GameState>, ReturnType<typeof dealState>]>([
    ['act 1, not stated, lives-here hidden, no items/job -> unrevealed', { act: 'one' }, 'unrevealed'],
    [
      'act 1, stated via state.stated, no items or job -> stated',
      { act: 'one', stated: ['third-crow/vouch'] },
      'stated',
    ],
    [
      'act 1, revealed via hidden reaches goal shown (addedGoals), missing hired -> stated',
      { act: 'one', addedGoals: ['lives-here'], inventory: { carried: ['mayors-approval'], pickedUp: [] } },
      'stated',
    ],
    [
      'act 1, stated, hired reached, missing approval/rosette -> stated',
      { act: 'one', stated: ['third-crow/vouch'], goals: ['hired'] },
      'stated',
    ],
    [
      'act 1, stated, hired + mayors-approval -> ready',
      {
        act: 'one',
        stated: ['third-crow/vouch'],
        goals: ['hired'],
        inventory: { carried: ['mayors-approval'], pickedUp: [] },
      },
      'ready',
    ],
    [
      'act 1, stated, hired + mayors-rosette (via any) -> ready',
      {
        act: 'one',
        stated: ['third-crow/vouch'],
        goals: ['hired'],
        inventory: { carried: ['mayors-rosette'], pickedUp: [] },
      },
      'ready',
    ],
    [
      'act 1, already fired -> done',
      { act: 'one', fired: ['third-crow/vouch'] },
      'done',
    ],
    [
      'act 1, reaches goal reached another way -> done',
      { act: 'one', goals: ['lives-here'] },
      'done',
    ],
    [
      'act 2 (when act one is over, even with empty goals/pastGoals) -> done',
      { act: 'two', goals: [], pastGoals: [] },
      'done',
    ],
  ])('%s', (_label, patch, expected) => {
    expect(dealState(content, stateAt(content, patch), 'third-crow', vouch)).toBe(expected);
  });

  it('marks a deal done only because its act is over as lapsed, never one that gave or reached its goal', () => {
    const facts = (patch: Partial<GameState>) =>
      dealFacts(content, stateAt(content, patch))['third-crow']?.find((d) => d.id === 'vouch');
    expect(facts({ act: 'two', goals: [], pastGoals: [] })).toEqual({ id: 'vouch', state: 'done', lapsed: true });
    expect(facts({ act: 'two', fired: ['third-crow/vouch'] })).toEqual({ id: 'vouch', state: 'done' });
    expect(facts({ act: 'one', goals: ['lives-here'] })).toEqual({ id: 'vouch', state: 'done' });
  });

  it('returns hidden when `when` fails and the gated act is not over', () => {
    const gated = loadDeals((json) => {
      json['content/characters.json'].characters.find((c: Json) => c.id === 'mayor').deals[0].when = [{ act: 'two' }];
      delete json['content/characters.json'].characters.find((c: Json) => c.id === 'mayor').deals[0].reaches;
    });
    const deal = dealOf(gated, 'mayor', 'rosette');
    expect(dealState(gated, stateAt(gated, { act: 'one' }), 'mayor', deal)).toBe('hidden');
    expect(dealState(gated, stateAt(gated, { act: 'two' }), 'mayor', deal)).toBe('ready');
  });

  it('selects the first matching notYet entry while stated', () => {
    const noJob = stateAt(content, { act: 'one', stated: ['third-crow/vouch'] });
    expect(dealNotYet(content, noJob, vouch)).toBe('No honest work yet: no vouching.');
    const hasJob = stateAt(content, { act: 'one', stated: ['third-crow/vouch'], goals: ['hired'] });
    expect(dealNotYet(content, hasJob, vouch)).toBe('You still need proof someone in charge backs you.');
  });

  it('has no failed state for judge:model deals (persuasion is always recoverable, D11)', () => {
    const rosette = dealOf(content, 'mayor', 'rosette');
    expect(dealState(content, stateAt(content, { act: 'one' }), 'mayor', rosette)).toBe('ready');
  });
});

describe('deal validator (#545, #552) and sheet consistency', () => {
  it('accepts the full worked deals fixture cleanly', () => {
    expect(validateContent(dealsFiles())).toEqual([]);
  });

  it('refuses reaches pointing to a goal of an act forbidden by when', () => {
    const issues = validateContent(
      dealsFiles((json) => {
        const mayor = json['content/characters.json'].characters.find((c: Json) => c.id === 'mayor');
        mayor.deals[0].when = [{ act: 'two' }];
      }),
    );
    expect(issues).toContainEqual(
      expect.objectContaining({
        field: 'characters[1].deals[0].reaches',
        message: expect.stringMatching(/goal of act "one".*does not allow/),
      }),
    );

    const negated = validateContent(
      dealsFiles((json) => {
        const mayor = json['content/characters.json'].characters.find((c: Json) => c.id === 'mayor');
        mayor.deals[0].when = [{ not: { act: 'one' } }];
      }),
    );
    expect(negated).toContainEqual(expect.objectContaining({ field: 'characters[1].deals[0].reaches' }));
  });

  it('refuses judge:model without say, judge:model with show, and judge:engine with neither show nor requires', () => {
    const issues = validateContent(
      dealsFiles((json) => {
        const mayor = json['content/characters.json'].characters.find((c: Json) => c.id === 'mayor');
        delete mayor.deals[0].say;
        mayor.deals[0].show = ['guitar'];
        const bartender = json['content/characters.json'].characters.find((c: Json) => c.id === 'bartender');
        delete bartender.deals[0].requires;
      }),
    );
    const messages = issues.map((i) => `${i.field}: ${i.message}`);
    expect(messages).toEqual(
      expect.arrayContaining([
        'characters[1].deals[0].say: is required for a model-judged deal',
        'characters[1].deals[0].show: goes only with judge: "engine"',
        'characters[2].deals[0].judge: an engine-judged deal must have show items or requires conditions',
      ]),
    );
  });

  it('refuses item names from show/requires-has and digits in asks or notYet', () => {
    const issues = validateContent(
      dealsFiles((json) => {
        const russell = json['content/characters.json'].characters.find((c: Json) => c.id === 'third-crow');
        russell.deals[1].asks = "Bring the Mayor's approval and 2 references";
        russell.deals[1].notYet[0].text = "Need the Mayor's rosette and 100 fans";
      }),
    );
    const messages = issues.map((i) => `${i.field}: ${i.message}`);
    expect(messages).toEqual(
      expect.arrayContaining([
        expect.stringMatching(/deals\[1\]\.asks:.*digits/),
        expect.stringMatching(/deals\[1\]\.asks:.*names item "Mayor's approval"/),
        expect.stringMatching(/deals\[1\]\.notYet\[0\]\.text:.*digits/),
        expect.stringMatching(/deals\[1\]\.notYet\[0\]\.text:.*names item "Mayor's rosette"/),
      ]),
    );
  });

  it('refuses duplicate deal ids and deal ids colliding with triggers', () => {
    const issues = validateContent(
      dealsFiles((json) => {
        const mayor = json['content/characters.json'].characters.find((c: Json) => c.id === 'mayor');
        mayor.triggers = [{ id: 'rosette', condition: 'x', onFire: [{ effects: [] }] }];
        mayor.deals.push({ ...mayor.deals[0] });
      }),
    );
    const messages = issues.map((i) => `${i.field}: ${i.message}`);
    expect(messages).toEqual(
      expect.arrayContaining([
        "characters[1].deals[0].id: is used by one of the character's triggers",
        "characters[1].deals[1].id: is used by another of the character's deals",
      ]),
    );
  });

  it('validates choose:plays and $choice in join effects (#552)', () => {
    const noPlays = validateContent(
      dealsFiles((json) => {
        const mayor = json['content/characters.json'].characters.find((c: Json) => c.id === 'mayor');
        mayor.deals[0].choose = { from: 'plays' };
      }),
    );
    expect(noPlays).toContainEqual(
      expect.objectContaining({
        field: 'characters[1].deals[0].choose',
        message: expect.stringMatching(/has no plays/),
      }),
    );

    const wrongChar = validateContent(
      dealsFiles((json) => {
        const elvis = json['content/characters.json'].characters.find((c: Json) => c.id === 'elvis');
        elvis.deals[0].gives.effects = [{ join: 'busker', as: '$choice' }];
      }),
    );
    expect(wrongChar).toContainEqual(
      expect.objectContaining({
        field: 'characters[3].deals[0].gives.effects[0].as',
        message: expect.stringMatching(/only when joining "elvis"/),
      }),
    );

    const outsideChoose = validateContent(
      dealsFiles((json) => {
        const elvis = json['content/characters.json'].characters.find((c: Json) => c.id === 'elvis');
        delete elvis.deals[0].choose;
      }),
    );
    expect(outsideChoose).toContainEqual(
      expect.objectContaining({
        field: 'characters[3].deals[0].gives.effects[0].as',
        message: '"$choice" is not a known instrument',
      }),
    );
  });

  it('warns when a choose deal never uses $choice or a repeat deal has no gate', () => {
    // Base fixture has `milk` (repeat: true without requires or non-act when) -> warns, no error.
    const base = readContent(dealsFiles());
    expect(base.issues).toEqual([]);
    expect(base.warnings).toContainEqual({
      file: 'content/characters.json',
      field: 'characters[2].deals[1].repeat',
      message: expect.stringMatching(/no gate/i),
    });
    // Elvis's `join` has `repeat: true` WITH `requires` -> no repeat warning.
    expect(base.warnings.some((w) => w.field.includes('characters[3].deals[0]'))).toBe(false);

    // Gating a repeat deal via `requires` or a non-act `when` clears the warning.
    const gatedByRequires = readContent(
      dealsFiles((json) => {
        const bartender = json['content/characters.json'].characters.find((c: Json) => c.id === 'bartender');
        bartender.deals[1].requires = [{ not: { has: 'glass-of-milk' } }];
      }),
    );
    expect(gatedByRequires.warnings).toEqual([]);

    const gatedByWhen = readContent(
      dealsFiles((json) => {
        const bartender = json['content/characters.json'].characters.find((c: Json) => c.id === 'bartender');
        bartender.deals[1].when = [{ act: 'one' }, { not: { flag: 'served-milk' } }];
      }),
    );
    expect(gatedByWhen.warnings).toEqual([]);

    // Act-only `when` is not a repeat gate -> still warns.
    const actOnlyWhen = readContent(
      dealsFiles((json) => {
        const bartender = json['content/characters.json'].characters.find((c: Json) => c.id === 'bartender');
        bartender.deals[1].when = [{ act: 'one' }];
      }),
    );
    expect(actOnlyWhen.warnings).toContainEqual(
      expect.objectContaining({ field: 'characters[2].deals[1].repeat', message: expect.stringMatching(/no gate/i) }),
    );

    // A `choose` deal that hardcodes an instrument instead of using `$choice` warns (non-blocking).
    const unusedChoice = readContent(
      dealsFiles((json) => {
        const elvis = json['content/characters.json'].characters.find((c: Json) => c.id === 'elvis');
        elvis.deals[0].gives.effects = [{ join: 'elvis', as: 'guitar' }];
      }),
    );
    expect(unusedChoice.issues).toEqual([]);
    expect(unusedChoice.warnings).toContainEqual({
      file: 'content/characters.json',
      field: 'characters[3].deals[0].choose',
      message: 'never uses "$choice" in gives.effects',
    });
  });

  it('allows sheets to omit deals and validates optional sheet deals with unified notYet shape', () => {
    // Sheet omits deals altogether -> valid (deals live once in content/characters.json).
    const omitted = dealsFiles((json) => {
      json['characters/elvis.json'] = {
        name: 'Elvis Parsley',
        sheet: 'You are Elvis Parsley.',
        canned: 'Not yet, kid.',
      };
    });
    expect(validateContent(omitted)).toEqual([]);

    // Optional sheet deals use unified `notYet: [{ when?, text }]`.
    const ok = dealsFiles((json) => {
      json['characters/elvis.json'] = {
        name: 'Elvis Parsley',
        sheet: 'You are Elvis Parsley.',
        canned: 'Not yet, kid.',
        deals: [
          {
            id: 'join',
            asks: 'a real name on the High Street before joining a band',
            line: 'All right, kid — count me in!',
            notYet: [{ text: 'Come back when folk on the High Street know your name.' }],
            done: "You're already in the cat's band.",
            choices: ['guitar', 'bass', 'vocals'],
          },
        ],
      };
    });
    expect(validateContent(ok)).toEqual([]);

    // Legacy `not_yet: [string]` is refused, and drifted fields are caught.
    const mismatch = dealsFiles((json) => {
      json['characters/elvis.json'] = {
        name: 'Elvis Parsley',
        sheet: 'You are Elvis Parsley.',
        canned: 'Not yet, kid.',
        deals: [
          {
            id: 'join',
            asks: 'different wording',
            line: 'All right, kid — count me in!',
            not_yet: ['Come back when folk on the High Street know your name.'],
            done: "You're already in the cat's band.",
            choices: ['guitar'],
          },
        ],
      };
    });
    const problems = validateContent(mismatch).map((i) => `${i.field}: ${i.message}`);
    expect(problems).toEqual(
      expect.arrayContaining([
        'deals[0].asks: does not match deal "join" in content/characters.json',
        'deals[0].not_yet: use "notYet" ([{ when?, text }]), not "not_yet"',
        'deals[0].choices: does not match deal "join" in content/characters.json',
      ]),
    );
  });
});

describe('deals in play (#546): reveal, Show, Say, Ask, settledness, save', () => {
  const content = loadDeals();

  it('plays Russell vouch via model reveal + Show command (#535 interface) and shuts off once done', () => {
    const start = stateAt(content, {
      talking: 'third-crow',
      goals: ['hired'],
      inventory: { carried: ['mayors-approval'], pickedUp: ['mayors-approval'] },
    });
    // Cannot Show before revealed: itemShown fires with empty fired, deal not given.
    const beforeReveal = apply(content, start, { type: 'show', character: 'third-crow', item: 'mayors-approval' });
    expect(beforeReveal.events).toContainEqual({
      type: 'itemShown',
      character: 'third-crow',
      item: 'mayors-approval',
      fired: [],
    });
    expect(beforeReveal.events.some((e) => e.type === 'dealGiven')).toBe(false);
    expect(beforeReveal.state.fired).toEqual([]);

    // Model fires reveal:vouch -> adds goals, marks stated.
    const revealed = apply(content, start, { type: 'trigger', character: 'third-crow', trigger: 'reveal:vouch' });
    expect(revealed.events).toContainEqual({ type: 'dealRevealed', character: 'third-crow', deal: 'vouch' });
    expect(revealed.state.stated).toEqual(['third-crow/vouch']);
    expect(revealed.state.addedGoals).toEqual(expect.arrayContaining(['lives-here', 'get-approval', 'get-job']));
    expect(dealState(content, revealed.state, 'third-crow', dealOf(content, 'third-crow', 'vouch'))).toBe('ready');

    // Model cannot call give:vouch on an engine-judged show deal.
    expect(apply(content, revealed.state, { type: 'trigger', character: 'third-crow', trigger: 'give:vouch' }).state).toBe(
      revealed.state,
    );

    // Mid-chat Show command (#535 + #592) gives the deal deterministically and emits itemShown with kind 'deal'.
    const shown = apply(content, revealed.state, { type: 'show', character: 'third-crow', item: 'mayors-approval' });
    expect(shown.events).toContainEqual({ type: 'dealGiven', character: 'third-crow', deal: 'vouch' });
    expect(shown.events).toContainEqual({
      type: 'itemShown',
      character: 'third-crow',
      item: 'mayors-approval',
      fired: [{ kind: 'deal', id: 'vouch' }],
      line: "The seal of office, and honest work behind our bar? Fine. I'll vouch for you.",
    });
    expect(shown.events.some((e) => e.type === 'said')).toBe(false);
    expect(shown.state.goals).toContain('lives-here');
    expect(shown.state.fired).toContain('third-crow/vouch');
    expect(dealState(content, shown.state, 'third-crow', dealOf(content, 'third-crow', 'vouch'))).toBe('done');
    expect(settled(content, shown.state).spent).toContain('third-crow/vouch');
    expect(settled(content, shown.state).pending).not.toContain('third-crow/vouch');

    // Done shuts it off completely: showing again emits empty fired and does not re-give.
    expect(offers(content, shown.state, 'third-crow').filter((o) => o.kind === 'show')).toEqual([]);
    const afterDone = apply(content, shown.state, { type: 'show', character: 'third-crow', item: 'mayors-approval' });
    expect(afterDone.events).toContainEqual({
      type: 'itemShown',
      character: 'third-crow',
      item: 'mayors-approval',
      fired: [],
    });
    expect(afterDone.events.some((e) => e.type === 'dealGiven')).toBe(false);
  });

  // The model has said the character's line itself, so no `said` records the talk.
  it.each([
    ['revealed', 'third-crow', 'reveal:vouch', 'dealRevealed'],
    ['given', 'mayor', 'give:rosette', 'dealGiven'],
  ])('counts a deal %s by the model as a talk with its character', (_label, character, trigger, event) => {
    const start = stateAt(content, { talking: character });
    expect(start.met[character]?.how).not.toBe('talked');
    const { state, events } = apply(content, start, { type: 'trigger', character, trigger });
    expect(events.map((e) => e.type)).toContain(event);
    expect(events.some((e) => e.type === 'said')).toBe(false);
    expect(state.met[character]?.how).toBe('talked');
    expect(state.stamps?.talked?.[character]).toBeDefined();
  });

  it('returns trigger and deal matches in order in itemShown when both take the shown item', () => {
    const both = loadDeals((raw) => {
      const thirdCrow = raw['content/characters.json'].characters.find((c: { id: string }) => c.id === 'third-crow');
      thirdCrow.triggers = [
        {
          id: 'saw-approval',
          condition: 'the cat showed you the official approval',
          when: [{ has: 'mayors-approval' }],
          onFire: [{ effects: [{ set: 'inspected', to: true }] }],
          line: 'Let me inspect that seal.',
          useItem: 'mayors-approval',
        },
      ];
    });
    const start = stateAt(both, {
      talking: 'third-crow',
      goals: ['hired'],
      stated: ['third-crow/vouch'],
      inventory: { carried: ['mayors-approval'], pickedUp: ['mayors-approval'] },
    });
    const res = apply(both, start, { type: 'show', character: 'third-crow', item: 'mayors-approval' });
    expect(res.events).toContainEqual({
      type: 'itemShown',
      character: 'third-crow',
      item: 'mayors-approval',
      fired: [
        { kind: 'trigger', id: 'saw-approval' },
        { kind: 'deal', id: 'vouch' },
      ],
      line: "Let me inspect that seal. The seal of office, and honest work behind our bar? Fine. I'll vouch for you.",
    });
    expect(res.state.flags.inspected).toBe(true);
    expect(res.state.goals).toContain('lives-here');
  });

  it('plays Russell vouch offline via Ask face then Show face', () => {
    const start = stateAt(content, {
      talking: 'third-crow',
      goals: ['meet-crows', 'hired'],
      inventory: { carried: ['mayors-rosette'], pickedUp: ['mayors-rosette'] },
    });
    expect(offers(content, start, 'third-crow')).toEqual([
      { kind: 'deal', deal: 'vouch', action: 'reveal', text: 'What would it take?' },
    ]);
    const asked = apply(content, start, { type: 'offer', character: 'third-crow', deal: 'vouch', action: 'reveal' });
    expect(asked.state.stated).toEqual(['third-crow/vouch']);
    expect(asked.state.talking).toBeUndefined();
    expect(asked.events).toContainEqual(
      expect.objectContaining({ type: 'said', by: 'third-crow', line: expect.stringContaining('Bring proof') }),
    );

    // Re-open talk offline -> now offers Show: Mayor's rosette!
    const reopened = { ...asked.state, talking: 'third-crow', saying: null, cue: null };
    expect(offers(content, reopened, 'third-crow')).toEqual([
      { kind: 'show', item: 'mayors-rosette', name: "Mayor's rosette" },
    ]);
    const shown = apply(content, reopened, { type: 'offer', character: 'third-crow', item: 'mayors-rosette' });
    expect(shown.state.goals).toContain('lives-here');
    expect(shown.events).toContainEqual(
      expect.objectContaining({ type: 'said', by: 'third-crow', line: expect.stringContaining("I'll vouch for you.") }),
    );
    expect(offers(content, { ...shown.state, talking: 'third-crow' }, 'third-crow')).toEqual([]);
  });

  it('plays judge:model deal (Mayor rosette) both by model give and offline Say', () => {
    const start = stateAt(content, { talking: 'mayor' });
    // Model gives it.
    const byModel = apply(content, start, { type: 'trigger', character: 'mayor', trigger: 'give:rosette' });
    expect(byModel.events).toContainEqual({ type: 'dealGiven', character: 'mayor', deal: 'rosette' });
    expect(byModel.state.inventory.carried).toContain('mayors-rosette');
    expect(byModel.state.goals).toContain('rosette-goal');
    expect(settled(content, byModel.state).spent).toContain('mayor/rosette');

    // Offline Say face.
    expect(offers(content, start, 'mayor')).toEqual([
      { kind: 'deal', deal: 'rosette', action: 'give', text: "I'm staying in Punland for good." },
    ]);
    const offline = apply(content, start, { type: 'offer', character: 'mayor', deal: 'rosette', action: 'give' });
    expect(offline.state.inventory.carried).toContain('mayors-rosette');
    expect(offline.events).toContainEqual(
      expect.objectContaining({ type: 'said', by: 'mayor', line: 'Then wear my rosette with pride, young cat.' }),
    );
  });

  it('supports engine requires-only deals (bartender hire) and reports helpsWith and gameFacts.deals', () => {
    const before = stateAt(content, { talking: 'bartender' });
    expect(helpsWith(content, before, 'bartender')).toContain('hired');
    expect(gameFacts(content, before).deals?.bartender).toEqual([
      { id: 'hire', state: 'stated', not_yet: conditionId([]) },
      { id: 'milk', state: 'ready', can_give: true },
    ]);

    const ready = stateAt(content, { talking: 'bartender', flags: { 'chores-done': true } });
    expect(gameFacts(content, ready).deals?.bartender?.[0]).toEqual({ id: 'hire', state: 'ready', can_give: true });
    const hired = apply(content, ready, { type: 'offer', character: 'bartender', deal: 'hire', action: 'give' });
    expect(hired.state.goals).toContain('hired');
  });

  it('saves and restores state.stated', () => {
    const start = stateAt(content, { talking: 'third-crow' });
    const revealed = apply(content, start, { type: 'trigger', character: 'third-crow', trigger: 'reveal:vouch' }).state;
    const saved = { ...toSave(revealed, content), savedAt: '2026-12-07T00:00:00Z' };
    expect(isSaveGame(saved)).toBe(true);
    expect(saved.stated).toEqual(['third-crow/vouch']);
    expect(fromSave(saved, content).stated).toEqual(['third-crow/vouch']);
    expect(toSave(newGame(content), content).stated).toBeUndefined();
  });
});

describe('deal options for RECRUIT and FAVOUR (#552): choose and repeat', () => {
  const content = loadDeals();

  // Dialogue spec, "Deals in play": a musician not ready to join is still asked, and says what it still wants (#608).
  it('asks a musician to join before they are ready: the character says what it still wants', () => {
    const elvisJoin = dealOf(content, 'elvis', 'join');
    const low = stateAt(content, { talking: 'elvis', stats: { fame: 100, skill: 1 } });
    const asked = apply(content, low, { type: 'offer', character: 'elvis', deal: 'join', action: 'ask' });
    const expected = dealNotYet(content, low, elvisJoin) ?? elvisJoin.asks;
    expect(asked.events).toContainEqual(expect.objectContaining({ type: 'said', line: expected, by: 'elvis' }));
    expect(asked.state.band).toEqual([]);
    expect(dealState(content, asked.state, 'elvis', elvisJoin)).toBe('stated');
    // Asking for a give face that is not on offer does nothing.
    expect(apply(content, low, { type: 'offer', character: 'elvis', deal: 'join', action: 'give', choice: 'bass' }).state).toBe(low);
  });

  it('recruits Elvis on any of his three instruments (model and offline) and allows re-recruitment after leaving', () => {
    const elvisJoin = dealOf(content, 'elvis', 'join');
    // Below threshold: stated, no join offers, but the player can still ask him to join (#608).
    const low = stateAt(content, { talking: 'elvis', stats: { fame: 100, skill: 1 } });
    expect(dealState(content, low, 'elvis', elvisJoin)).toBe('stated');
    expect(offers(content, low, 'elvis')).toEqual([
      { kind: 'deal', deal: 'join', action: 'ask', text: 'Will you join my band?', joins: true },
    ]);

    // At threshold: ready, offline offers all 3 instruments.
    const ready = stateAt(content, { talking: 'elvis', stats: { fame: 400, skill: 1 } });
    expect(dealState(content, ready, 'elvis', elvisJoin)).toBe('ready');
    expect(offers(content, ready, 'elvis')).toEqual([
      { kind: 'deal', deal: 'join', action: 'give', choice: 'guitar', text: 'Ask to join: on guitar', joins: true },
      { kind: 'deal', deal: 'join', action: 'give', choice: 'bass', text: 'Ask to join: on bass', joins: true },
      { kind: 'deal', deal: 'join', action: 'give', choice: 'vocals', text: 'Ask to join: on vocals', joins: true },
    ]);

    // Offline pick joins on bass and moves deal to done while inBand.
    const joinedOffline = apply(content, ready, {
      type: 'offer',
      character: 'elvis',
      deal: 'join',
      action: 'give',
      choice: 'bass',
    });
    expect(joinedOffline.state.band).toEqual([{ character: 'elvis', instrument: 'bass' }]);
    expect(joinedOffline.state.stats.skill).toBe(3);
    expect(dealState(content, joinedOffline.state, 'elvis', elvisJoin)).toBe('done');
    expect(offers(content, { ...joinedOffline.state, talking: 'elvis' }, 'elvis')).toEqual([]);

    // Model give requires valid choice; joins on vocals.
    expect(apply(content, ready, { type: 'trigger', character: 'elvis', trigger: 'give:join' }).state).toBe(ready);
    expect(
      apply(content, ready, { type: 'trigger', character: 'elvis', trigger: 'give:join', choice: 'kazoo' }).state,
    ).toBe(ready);
    const joinedModel = apply(content, ready, {
      type: 'trigger',
      character: 'elvis',
      trigger: 'give:join',
      choice: 'vocals',
    });
    expect(joinedModel.state.band).toEqual([{ character: 'elvis', instrument: 'vocals' }]);
    expect(joinedModel.state.stats.fame).toBe(408);
    expect(dealState(content, joinedModel.state, 'elvis', elvisJoin)).toBe('done');

    // After Elvis leaves the band, he can be re-recruited!
    const quit: GameState = { ...joinedModel.state, band: [] };
    expect(dealState(content, quit, 'elvis', elvisJoin)).toBe('ready');
    const reRecruited = apply(content, quit, {
      type: 'trigger',
      character: 'elvis',
      trigger: 'give:join',
      choice: 'guitar',
    });
    expect(reRecruited.state.band).toEqual([{ character: 'elvis', instrument: 'guitar' }]);
  });

  // Dialogue spec, "Deals in play", scenario "Asked back too soon".
  it('Asked back too soon: a musician who left refuses with its `notYet`, though it joined without stating its terms', () => {
    const own = structuredClone(content);
    const elvisJoin = Object.assign(own.characters.elvis!.deals!.find((d) => d.id === 'join')!, { reveal: { effects: [], line: 'I want a big crowd.' } });
    const joined = apply(own, stateAt(own, { talking: 'elvis', stats: { fame: 400, skill: 1 } }), {
      type: 'trigger',
      character: 'elvis',
      trigger: 'give:join',
      choice: 'bass',
    }).state;
    expect(joined.band).toHaveLength(1);
    const left: GameState = { ...joined, band: [], stats: { ...joined.stats, fame: 100 }, talking: 'elvis' };
    expect(dealState(own, left, 'elvis', elvisJoin)).toBe('stated');
    const asked = apply(own, left, { type: 'offer', character: 'elvis', deal: 'join', action: 'ask' });
    expect(asked.events).toContainEqual(expect.objectContaining({ type: 'said', line: dealNotYet(own, left, elvisJoin) ?? elvisJoin.asks, by: 'elvis' }));
    expect(asked.state.band).toEqual([]);
  });

  it('allows a repeat:true deal (bartender milk) to fire twice', () => {
    const start = stateAt(content, { talking: 'bartender' });
    const first = apply(content, start, { type: 'trigger', character: 'bartender', trigger: 'give:milk' });
    expect(first.state.inventory.carried).toContain('glass-of-milk');
    expect(first.state.stats.fame).toBe(1);
    expect(dealState(content, first.state, 'bartender', dealOf(content, 'bartender', 'milk'))).toBe('ready');

    const second = apply(content, first.state, { type: 'trigger', character: 'bartender', trigger: 'give:milk' });
    expect(second.state.stats.fame).toBe(2);
    expect(dealState(content, second.state, 'bartender', dealOf(content, 'bartender', 'milk'))).toBe('ready');
  });
});

describe('multi-fire in frontend dialogue panel and service (#536)', () => {
  it('BackendDialogue accepts fired as string[], legacy string, and choices map', async () => {
    const multi = {
      line: 'Three yeses, and bring proof.',
      options: [{ text: 'Got it.' }],
      ended: false,
      fired: ['reveal:crows-rules', 'reveal:vouch'],
    };
    const withChoice = {
      line: 'Count me in on bass!',
      options: [{ text: 'Great!' }],
      ended: false,
      fired: ['give:join'],
      choices: { 'give:join': 'bass' },
    };
    const make = (body: object) =>
      new BackendDialogue({
        game: null,
        base: '',
        headers: () => ({}),
        fetch: async () => new Response(JSON.stringify(body), { status: 200 }),
      });
    expect(await make(multi).turn('third-crow', 'Can I play?', [])).toEqual(multi);
    expect(await make(withChoice).turn('elvis', 'Join on bass!', [])).toEqual(withChoice);
  });

  // Dialogue spec, "Deals in play": with the AI answering, the join question is a button too (#608).
  it('offers "Will you join my band?" as a button while the AI answers', async () => {
    const content = loadDeals();
    const session = new GameSession(content, stateAt(content, { stats: { fame: 100, skill: 1 } }), { save: async () => {} });
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async () => ({ line: 'Thank you very much.', options: [{ text: 'Nice quiff.', reaches_goal: false }], goal_reached: false, ended: false }),
      },
      { left: () => {} },
    );
    document.body.append(panel.element);
    session.dispatch({ type: 'begin', talk: 'elvis' as never });
    const texts = () => [...panel.element.querySelectorAll('.dialogue-options button')].map((b) => b.textContent);
    await vi.waitFor(() => expect(texts()).toEqual(['1Nice quiff.', '2Will you join my band?']));
    panel.element.remove();
  });

  it('dispatches multiple fired actions in order in createDialoguePanel', async () => {
    const content = loadDeals();
    const session = new GameSession(content, stateAt(content), { save: async () => {} });
    let turns = 0;
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async () => {
          turns += 1;
          if (turns === 1) {
            return { line: '', options: [{ text: 'Can I play?' }], ended: false };
          }
          return {
            line: 'All three must agree, and you need proof you live here.',
            options: [{ text: 'Understood.' }],
            ended: false,
            fired: ['reveal:crows-rules', 'reveal:vouch'],
          };
        },
      },
      { left: () => {} },
    );
    document.body.append(panel.element);
    session.dispatch({ type: 'begin', talk: 'third-crow' as never });
    await vi.waitFor(() => expect(panel.element.querySelectorAll('.dialogue-options button')).toHaveLength(1));
    panel.element.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    await vi.waitFor(() => expect(session.state.stated).toEqual(['third-crow/crows-rules', 'third-crow/vouch']));
    expect(session.state.goals).toContain('meet-crows');
    expect(session.state.addedGoals).toContain('lives-here');
    panel.element.remove();
  });

  it('shows the first holding deal notYet line on the no-AI path when a deal is stated', async () => {
    const content = loadDeals();
    // Russell's vouch is stated, without `hired` -> first notYet entry holds.
    const noJob = stateAt(content, { stated: ['third-crow/vouch'], goals: ['meet-crows'] });
    const session = new GameSession(content, noJob, { save: async () => {} });
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async () => ({
          line: 'Prove you live here.',
          options: [],
          ended: true,
          reason: 'unavailable',
        }),
      },
      { left: () => {} },
    );
    document.body.append(panel.element);
    session.dispatch({ type: 'begin', talk: 'third-crow' as never });
    await vi.waitFor(() =>
      expect(panel.element.querySelector('.dialogue-line')?.textContent).toBe('No honest work yet: no vouching.'),
    );
    panel.element.remove();

    // With `hired` reached and backend completely offline (null) -> second notYet entry holds.
    const withJob = stateAt(content, { stated: ['third-crow/vouch'], goals: ['meet-crows', 'hired'] });
    const session2 = new GameSession(content, withJob, { save: async () => {} });
    const panel2 = createDialoguePanel(
      document,
      session2,
      { turn: async () => null },
      { left: () => {} },
    );
    document.body.append(panel2.element);
    session2.dispatch({ type: 'begin', talk: 'third-crow' as never });
    await vi.waitFor(() =>
      expect(panel2.element.querySelector('.dialogue-line')?.textContent).toBe(
        'You still need proof someone in charge backs you.',
      ),
    );
    panel2.element.remove();
  });

  it('counts a deal given as a week action across trigger, offer, interact, and chat show (once)', () => {
    const content = loadDeals((json) => {
      json['content/rooms/pub.json'].hotspots.push({
        id: 'stage',
        name: 'Stage',
        verb: 'Play',
        target: { node: 'stage' },
        walkTo: { x: 400, y: 550 },
        interactions: [{ verb: 'look', effects: [{ say: 'Showtime!' }] }],
      });
      json['content/weeks.json'] = {
        actions: 4,
        show: { room: 'pub', hotspot: 'stage' },
        from: { act: json['content/acts.json'].acts[0].id },
        nudge: 'Showtime!',
      };
    });

    // Week 1 starts with 4 actions left.
    let state = stateAt(content, { talking: 'third-crow', goals: ['meet-crows'], stated: [], steps: 0, week: 1, weekStartStep: 0 });
    expect(weekActionsLeft(content, state)).toBe(4);

    // Revealing a deal (`reveal:vouch`) does not advance steps.
    const revealed = apply(content, state, { type: 'trigger', character: 'third-crow', trigger: 'reveal:vouch' });
    state = revealed.state;
    expect(revealed.events.some((e) => e.type === 'dealRevealed' && e.deal === 'vouch')).toBe(true);
    expect(state.steps).toBe(0);
    expect(weekActionsLeft(content, state)).toBe(4);

    // 1. Model-judged deal given via trigger (`give:rosette`) -> counts as 1 action (steps 1, 3 left).
    state = { ...state, talking: 'mayor' };
    const givenTrigger = apply(content, state, { type: 'trigger', character: 'mayor', trigger: 'give:rosette' });
    state = givenTrigger.state;
    expect(givenTrigger.events.some((e) => e.type === 'dealGiven' && e.deal === 'rosette')).toBe(true);
    expect(state.steps).toBe(1);
    expect(weekActionsLeft(content, state)).toBe(3);

    // 2. Offline deal offer (`offer` give on Elvis) -> counts as 1 action (steps 2, 2 left).
    state = { ...state, talking: 'elvis', stats: { ...state.stats, fame: 400 } };
    const givenOffer = apply(content, state, { type: 'offer', character: 'elvis', deal: 'join', action: 'give', choice: 'bass' });
    state = givenOffer.state;
    expect(givenOffer.events.some((e) => e.type === 'dealGiven' && e.deal === 'join')).toBe(true);
    expect(state.steps).toBe(2);
    expect(weekActionsLeft(content, state)).toBe(2);

    // 3. Chat Show matching a ready engine-judged deal -> counts once (steps 3, 1 left).
    state = {
      ...state,
      talking: 'third-crow',
      goals: ['meet-crows', 'hired'],
      inventory: {
        carried: [...state.inventory.carried, 'mayors-approval'],
        pickedUp: [...state.inventory.pickedUp, 'mayors-approval'],
      },
    };
    const shown = apply(content, state, { type: 'show', character: 'third-crow', item: 'mayors-approval' });
    state = shown.state;
    expect(shown.events.some((e) => e.type === 'dealGiven' && e.deal === 'vouch')).toBe(true);
    expect(state.steps).toBe(3);
    expect(weekActionsLeft(content, state)).toBe(1);

    // 4. Using an item on a character hotspot matching a ready engine-judged deal -> 4th action, weekShowDue fires!
    const { talking: _, ...notTalking } = state;
    state = {
      ...notTalking,
      fired: state.fired.filter((k) => k !== 'third-crow/vouch'),
      goals: ['meet-crows', 'hired'],
      selected: 'mayors-approval',
      at: { x: 400, y: 550 },
    };
    let res = apply(content, state, { type: 'activate', hotspot: 'third-crow' });
    const allEvents = [...res.events];
    for (let i = 0; i < 200 && (res.state.walk || res.state.cue); i++) {
      res = apply(content, res.state, { type: 'tick', dtMs: 50 });
      allEvents.push(...res.events);
    }
    expect(allEvents.some((e) => e.type === 'dealGiven' && e.deal === 'vouch')).toBe(true);
    expect(res.state.steps).toBe(4);
    expect(weekActionsLeft(content, res.state)).toBe(0);
    expect(allEvents).toContainEqual({ type: 'weekShowDue', week: 1, nudge: 'Showtime!' });
  });
});

describe('band-joining ergonomics (already-ready join deals, fixed-instrument joins, live chat)', () => {
  it('marks an unrevealed join deal immediately ready once its requires already hold', () => {
    const content = loadDeals((raw) => {
      const elvis = raw['content/characters.json'].characters.find((c: { id: string }) => c.id === 'elvis');
      elvis.deals[0].reveal = { effects: [], line: 'Get famous first, kid.' };
    });
    const elvisJoin = dealOf(content, 'elvis', 'join');
    // Below threshold: still unrevealed on first meet.
    const low = stateAt(content, { talking: 'elvis', stats: { fame: 100, skill: 1 } });
    expect(dealState(content, low, 'elvis', elvisJoin)).toBe('unrevealed');
    expect(offers(content, low, 'elvis')).toEqual([
      { kind: 'deal', deal: 'join', action: 'reveal', text: 'Will you join my band?', joins: true },
    ]);

    // Already at threshold: skips the outdated refusal/reveal step and offers joining immediately.
    const ready = stateAt(content, { talking: 'elvis', stats: { fame: 400, skill: 1 } });
    expect(dealState(content, ready, 'elvis', elvisJoin)).toBe('ready');
    expect(offers(content, ready, 'elvis').map((o) => (o.kind === 'deal' ? o.text : ''))).toEqual([
      'Ask to join: on guitar',
      'Ask to join: on bass',
      'Ask to join: on vocals',
    ]);
  });

  it('exposes joins:true offers for fixed-instrument join deals (like Jimi Hen-dricks) and deduplicates Ask', () => {
    const content = loadDeals((raw) => {
      const elvis = raw['content/characters.json'].characters.find((c: { id: string }) => c.id === 'elvis');
      elvis.deals = [
        {
          id: 'join-bass',
          asks: 'a band with buzz',
          reveal: { effects: [], line: 'Make some noise first.' },
          requires: [{ stat: 'fame', atLeast: 150 }, { not: { inBand: 'elvis' } }],
          notYet: [{ text: 'Not enough buzz yet.' }],
          judge: 'model',
          say: 'Join on bass?',
          gives: { effects: [{ join: 'elvis', as: 'bass' }], line: 'Count me in on bass!' },
          repeat: true,
        },
        {
          id: 'join-vocals',
          asks: 'a band with buzz',
          requires: [{ stat: 'fame', atLeast: 150 }, { not: { inBand: 'elvis' } }],
          notYet: [{ text: 'Not enough buzz yet.' }],
          judge: 'model',
          say: 'Join on vocals?',
          gives: { effects: [{ join: 'elvis', as: 'vocals' }], line: 'Count me in on vocals!' },
          repeat: true,
        },
      ];
    });

    // Below threshold: ONE deduplicated "Will you join my band?" button with joins: true.
    const low = stateAt(content, { talking: 'elvis', stats: { fame: 50, skill: 1 } });
    expect(offers(content, low, 'elvis')).toEqual([
      { kind: 'deal', deal: 'join-bass', action: 'reveal', text: 'Will you join my band?', joins: true },
    ]);

    // At threshold: offers both fixed instruments with joins: true.
    const ready = stateAt(content, { talking: 'elvis', stats: { fame: 200, skill: 1 } });
    expect(offers(content, ready, 'elvis')).toEqual([
      { kind: 'deal', deal: 'join-bass', action: 'give', text: 'Ask to join: on bass', joins: true },
      { kind: 'deal', deal: 'join-vocals', action: 'give', text: 'Ask to join: on vocals', joins: true },
    ]);
  });

  it('keeps the live AI conversation open when clicking "Will you join my band?" before ready', async () => {
    const content = loadDeals((raw) => {
      const elvis = raw['content/characters.json'].characters.find((c: { id: string }) => c.id === 'elvis');
      elvis.deals[0].reveal = { effects: [], line: 'Get famous first, kid.' };
    });
    const session = new GameSession(content, stateAt(content, { stats: { fame: 100, skill: 1 } }), { save: async () => {} });
    const replies: Array<string | null> = [];
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async (_char, text) => {
          replies.push(text);
          if (text === null) {
            return { line: 'Thank you very much.', options: [{ text: 'Nice quiff.' }], ended: false };
          }
          return {
            line: 'Get famous on the High Street first, kid.',
            options: [{ text: 'Fair enough.' }],
            ended: false,
          };
        },
      },
      { left: () => {} },
    );
    document.body.append(panel.element);
    session.dispatch({ type: 'begin', talk: 'elvis' as never });
    const joinBtn = () =>
      [...panel.element.querySelectorAll<HTMLButtonElement>('.dialogue-options button')].find((b) =>
        b.textContent?.includes('Will you join my band?'),
      );
    await vi.waitFor(() => expect(joinBtn()).toBeTruthy());
    joinBtn()!.click();
    await vi.waitFor(() => expect(replies).toEqual([null, 'Will you join my band?']));
    expect(session.state.stated).toContain('elvis/join');
    expect(session.state.talking).toBe('elvis');
    expect(panel.element.classList.contains('over')).toBe(false);
    panel.element.remove();
  });
});
