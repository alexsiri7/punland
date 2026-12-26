import { describe, expect, it } from 'vitest';
import { builtInGame, dialogueGame, loadBundle } from '../../src/app/games';
import { readManifest, SUPPORTED_SCHEMA } from '../../src/content';
import type { RoomId } from '../../src/domain';
import { fakeFetch, lighthouse, MANIFEST_URL, SITE } from './fixtures/bundle';

// Bundle loading (openspec/specs/bundle-loading): a game from a bundle is checked like the
// built-in one before it plays, and refused with its problems listed, never thrown.

const load = (files: ReturnType<typeof lighthouse>, manifest = MANIFEST_URL) => {
  const fetch = fakeFetch(files);
  return { fetch, loaded: loadBundle(new URL(manifest), new URL(SITE), fetch) };
};

describe('the manifest', () => {
  const manifest = { game: 'g', name: 'G', files: [] };

  it('plays any minor version of the supported major', () => {
    expect(readManifest({ ...manifest, schemaVersion: `${SUPPORTED_SCHEMA.major}.9`, credits: 'x' }).issues).toEqual([]);
  });

  it('refuses another major, naming both versions', () => {
    expect(readManifest({ ...manifest, schemaVersion: '2.0' }).issues).toEqual([
      { file: 'manifest.json', field: 'schemaVersion', message: 'is 2.0, and this game plays schema version 1.x only' },
    ]);
  });

  it('refuses a manifest without a game, a name, a version or its files', () => {
    expect(readManifest({}).issues.map((issue) => issue.field)).toEqual(['game', 'name', 'schemaVersion', 'files']);
  });

  it('refuses a game id the backend could not answer its characters for', () => {
    const version = { schemaVersion: '1.0' };
    for (const game of ['Lighthouse', 'light house', '-light', 'light/house', 'g'.repeat(41)])
      expect(readManifest({ ...manifest, ...version, game }).issues.map((issue) => issue.field), game).toEqual(['game']);
    expect(readManifest({ ...manifest, ...version, game: 'g'.repeat(40) }).issues).toEqual([]);
  });
});

describe('loading a bundle', () => {
  it('loads a second game, checked, with its own registry', async () => {
    const result = await load(lighthouse()).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.id).toBe('lighthouse');
    expect(result.game.name).toBe('The Lighthouse');
    expect(result.game.content.start.room).toBe('jetty');
    expect(Object.keys(result.game.registry)).toEqual(['scene/jetty', 'character/protagonist']);
  });

  it('refuses an unsupported major version having fetched only the manifest', async () => {
    const { fetch, loaded } = load(lighthouse(undefined, '2.0'));
    expect(await loaded).toEqual({
      problems: ['manifest.json schemaVersion: is 2.0, and this game plays schema version 1.x only'],
    });
    expect(fetch.asked).toEqual([MANIFEST_URL]);
  });

  it('loads an export of schema 1.46 with trigger notYet gate awareness (#531)', async () => {
    const withNotYet = lighthouse((json) => {
      json['content/characters.json'].characters.push({
        id: 'keeper',
        name: 'Keeper',
        model: 'character/protagonist',
        triggers: [
          {
            id: 'light-beacon',
            condition: 'you to light the beacon',
            when: [{ flag: 'oil-ready' }],
            notYet: [{ text: 'The lamp still needs good oil before it will burn.' }],
            onFire: [{ effects: [{ set: 'lit', to: true }] }],
          },
        ],
      });
      json['characters/keeper.json'] = {
        name: 'Keeper',
        sheet: 'You keep the lighthouse.',
        canned: 'Not yet.',
        triggers: [
          {
            id: 'light-beacon',
            condition: 'you to light the beacon',
            when: [{ flag: 'oil-ready' }],
            notYet: [{ text: 'The lamp still needs good oil before it will burn.' }],
          },
        ],
      };
    }, '1.46');
    const result = await load(withNotYet).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.characters.keeper?.triggers?.[0]?.notYet).toEqual([
      { text: 'The lamp still needs good oil before it will burn.' },
    ]);
  });

  it('refuses a bundle without the sheet of a character it lets the player talk to (#573)', async () => {
    const sheetless = lighthouse((json) => {
      json['content/characters.json'].characters.push({ id: 'keeper', name: 'Keeper', model: 'character/protagonist' });
      json['content/rooms/jetty.json'].hotspots[0].interactions.push({ verb: 'talk', effects: [{ talk: 'keeper' }] });
    });
    const result = await load(sheetless).loaded;
    expect('problems' in result && result.problems).toEqual([expect.stringMatching(/^characters\/keeper\.json: is missing/)]);
  });

  it('loads an export of schema 1.45 with props on places and prop states (#581)', async () => {
    const withProps = lighthouse((json) => {
      json['content/objects.json'].objects = [{ id: 'plate', name: 'Plate', model: 'object/plate' }];
      json['assets/models.json'].models.push({
        id: 'object/plate',
        kind: 'object',
        model3d: { file: 'models/objects/plate.glb', placeholder: false },
      });
      json['content/rooms/jetty.json'].props = [{ object: 'plate', at: 'table-1', state: 'full', becomes: 'empty', afterMs: 40_000 }];
    }, '1.45');
    // The schema is read; only the jetty's scene (coach-station.glb) lacks place_table-1 and plate.glb.
    const result = await load(withProps).loaded;
    expect('problems' in result && result.problems).toContain(
      'content/rooms/jetty.json props[0].at: "table-1" is not a place of public/models/scenes/jetty.glb: it has no node "place_table-1"',
    );
  });

  it('loads an export of schema 1.44 with game-wide says lines (#530)', async () => {
    const withSays = lighthouse((json) => {
      json['content/says.json'] = {
        says: [{ when: [{ flag: 'lit' }], text: 'Folk on the jetty are talking about the beacon.' }],
      };
    }, '1.44');
    const result = await load(withSays).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.says).toEqual([
      { when: [{ flag: 'lit' }], text: 'Folk on the jetty are talking about the beacon.' },
    ]);
  });

  it('keeps what the validator warns of with the game it loads (#578)', async () => {
    const withDigit = lighthouse((json) => {
      json['content/says.json'] = { says: [{ text: 'The beacon can be seen for 12 miles.' }] };
    });
    const result = await load(withDigit).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.warnings).toEqual([expect.stringMatching(/^content\/says\.json says\[0\]\.text: /)]);
  });

  it('loads an export of schema 1.42 with a line said with a gesture and a mood (#499)', async () => {
    const said = lighthouse((json) => {
      json['content/rooms/jetty.json'].hotspots[0].interactions[0].effects = [
        { say: 'Ahoy.', gesture: 'wave', mood: 'curious' },
      ];
    }, '1.42');
    const result = await load(said).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.rooms.jetty?.hotspots[0]?.interactions[0]?.effects[0]).toEqual({
      say: 'Ahoy.',
      gesture: 'wave',
      mood: 'curious',
    });
  });

  it('loads an export of schema 1.41 with an interaction clip (#500)', async () => {
    const clip = lighthouse((json) => {
      json['content/rooms/jetty.json'].hotspots[0].interactions[0].clip = 'point';
    }, '1.41');
    const result = await load(clip).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.rooms.jetty?.hotspots[0]?.interactions[0]?.clip).toBe('point');
  });

  it('reads an export of schema 1.40 with doors, and checks its scene has their leaves (#503)', async () => {
    const doors = lighthouse((json) => {
      json['content/rooms/jetty.json'].hotspots[0].door = true;
      json['content/rooms/jetty.json'].hotspots[0].interactions[0].effects = [{ goTo: 'jetty', via: 'board' }];
    }, '1.40');
    const result = await load(doors).loaded;
    // The schema is read: what stops it is only that the scene (the coach station's) has no leaf for the board.
    expect('problems' in result && result.problems).toEqual([
      'public/models/scenes/jetty.glb nodes: leaf_board: has no node "leaf_board" for the door "board" of content/rooms/jetty.json',
      'public/models/scenes/jetty.glb nodes: spawn_board: has no node "spawn_board" for the door "board" of content/rooms/jetty.json',
    ]);
  });

  it('loads an export of schema 1.39 that sits and stands (#502)', async () => {
    const seats = lighthouse((json) => {
      json['content/items.json'].items.lamp.onUse = [{ effects: [{ sit: 'bench-1' }, { stand: true }] }];
    }, '1.39');
    const result = await load(seats).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.items.lamp?.onUse?.[0]?.effects).toEqual([{ sit: 'bench-1' }, { stand: true }]);
  });

  it('loads an export of schema 1.38 that gestures and performs (#498)', async () => {
    const clips = lighthouse((json) => {
      json['content/items.json'].items.lamp.onUse = [{ effects: [{ gesture: 'shrug' }, { perform: 'sing' }, { perform: null }] }];
    }, '1.38');
    const result = await load(clips).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.items.lamp?.onUse?.[0]?.effects).toEqual([{ gesture: 'shrug' }, { perform: 'sing' }, { perform: null }]);
  });

  it('loads an export of schema 1.37 with an instrument played with a stage loop (#486)', async () => {
    const band = lighthouse((json) => {
      json['content/instruments.json'] = { instruments: [{ id: 'horn', name: 'Trumpet', clip: 'trumpet' }] };
    }, '1.37');
    const result = await load(band).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.instruments.horn?.clip).toBe('trumpet');
  });

  it('loads an export of schema 1.36 that puts on an item and asks what is worn (#483)', async () => {
    const wearing = lighthouse((json) => {
      json['content/items.json'].items.lamp.onUse = [
        { when: [{ not: { wearing: 'lamp' } }], effects: [{ wear: 'lamp' }] },
        { effects: [{ takeOff: 'lamp' }] },
      ];
    }, '1.36');
    const result = await load(wearing).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.items.lamp?.onUse?.[0]?.effects).toEqual([{ wear: 'lamp' }]);
  });

  it("loads an export of schema 1.35 with an act's opening (#481)", async () => {
    const opening = lighthouse((json) => {
      json['content/acts.json'].acts[0].onStart = [{ say: 'It begins.' }, { set: 'begun', to: true }];
    }, '1.35');
    const result = await load(opening).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.acts[0]?.onStart).toEqual([{ say: 'It begins.' }, { set: 'begun', to: true }]);
  });

  it("loads an export of schema 1.34 with an act's start room (#474)", async () => {
    const starting = lighthouse((json) => {
      const jetty = json['content/rooms/jetty.json'];
      json['content/acts.json'].acts[0].start = { room: 'jetty', at: jetty.start };
    }, '1.34');
    const result = await load(starting).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.acts[0]?.start).toMatchObject({ room: 'jetty' });
  });

  it('loads an export of schema 1.31 with goals to ask about and knowledge that answers one (#443)', async () => {
    const asking = lighthouse((json) => {
      json['content/acts.json'].acts[0].goals = [
        { id: 'light', name: 'Light the lamp', ask: 'How do I light the lamp?' },
        { id: 'arrive', name: 'Arrive', ask: false },
      ];
      json['content/knowledge.json'] = {
        questions: [{ id: 'tide', text: 'When is high tide?' }],
        knowledge: [{ id: 'oil', answers: ['light', 'tide'], fact: 'The oil is in the shed.', line: 'Oil, in the shed.', common: true }],
      };
    }, '1.31');
    const result = await load(asking).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.acts[0]?.goals.map((g) => g.ask)).toEqual(['How do I light the lamp?', false]);
    expect(result.game.content.knowledge.oil?.answers).toEqual(['light', 'tide']);
  });

  it('loads an export of schema 1.107 with a cloud of smoke', async () => {
    const smoking = lighthouse((json) => {
      const hotspot = json['content/rooms/jetty.json'].hotspots[0];
      hotspot.interactions[0].effects = [{ smoke: [hotspot.id], ms: 900 }];
    }, '1.107');
    const result = await load(smoking).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    const hotspot = result.game.content.rooms['jetty' as RoomId]!.hotspots[0]!;
    expect(hotspot.interactions[0]?.effects[0]).toEqual({ smoke: [hotspot.id], ms: 900 });
  });

  it('loads an export of schema 1.23 that fades the view (#407)', async () => {
    const fading = lighthouse((json) => {
      json['content/rooms/jetty.json'].hotspots[0].interactions[0].effects = [
        { fade: 'out', colour: 'white', ms: 600 },
        { say: 'High tide at nine.' },
        { fade: 'in' },
      ];
    }, '1.23');
    const result = await load(fading).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.rooms['jetty' as RoomId]?.hotspots[0]?.interactions[0]?.effects[0]).toEqual({
      fade: 'out',
      colour: 'white',
      ms: 600,
    });
  });

  it("loads an export of schema 1.32 whose characters face a point and turn (#452)", async () => {
    const facing = lighthouse((json) => {
      json['content/characters.json'].characters = [{ id: 'keeper', name: 'Keeper', model: 'character/protagonist' }];
      const room = json['content/rooms/jetty.json'];
      room.hotspots.push({
        id: 'keeper',
        name: 'Keeper',
        verb: 'Talk to',
        target: { entity: 'keeper', at: { x: 1, z: -0.5 }, faces: { x: -1, z: -0.5 } },
        walkTo: room.start,
        interactions: [{ verb: 'look', effects: [{ face: 'player', by: 'keeper' }, { face: 'camera', by: 'keeper' }] }],
      });
    }, '1.32');
    const result = await load(facing).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    const keeper = result.game.content.rooms['jetty' as RoomId]?.hotspots[1];
    expect(keeper?.target).toMatchObject({ entity: 'keeper', faces: { x: -1, y: -0.5 } });
    expect(keeper?.interactions[0]?.effects).toEqual([
      { face: 'player', by: 'keeper' },
      { face: 'camera', by: 'keeper' },
    ]);
  });

  it('loads an export of schema 1.25 with a watch (#406)', async () => {
    const watched = lighthouse((json) => {
      json['content/watches.json'] = {
        watches: [{ id: 'dusk', when: [{ flag: 'lit' }], effects: [{ say: 'The light is on.' }], repeat: false }],
      };
    }, '1.25');
    const result = await load(watched).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.watches.map((w) => w.id)).toEqual(['dusk']);
  });

  it('loads an export of schema 1.27 with a band (#405)', async () => {
    const band = lighthouse((json) => {
      json['content/instruments.json'] = { instruments: [{ id: 'fiddle', name: 'Fiddle' }] };
      json['content/stats.json'].stats = [{ id: 'crowd', name: 'Crowd', start: 0 }];
      json['content/characters.json'].characters = [
        {
          id: 'keeper',
          name: 'Keeper',
          model: 'character/protagonist',
          plays: [{ instrument: 'fiddle', skill: 2, raises: [{ stat: 'crowd', by: 5 }] }],
        },
      ];
      const look = json['content/rooms/jetty.json'].hotspots[0].interactions[0];
      look.when = [{ not: { inBand: 'keeper' } }, { bandSize: { atMost: 0 } }];
      look.effects = [{ join: 'keeper', as: 'fiddle' }, { say: 'A tune for the tide.' }];
    }, '1.27');
    const result = await load(band).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.instruments).toEqual({ fiddle: { id: 'fiddle', name: 'Fiddle' } });
    expect(result.game.content.characters['keeper']?.plays).toEqual([
      { instrument: 'fiddle', skill: 2, raises: [{ stat: 'crowd', by: 5 }] },
    ]);
  });

  it('loads an export of schema 1.22 with hidden, added-up and compared stats (#399 to #402)', async () => {
    const scored = lighthouse((json) => {
      json['content/stats.json'].stats = [
        { id: 'music', name: 'Music', start: 1, hidden: true },
        { id: 'looks', name: 'Looks', start: 2, hidden: true },
        { id: 'total', name: 'Score', sumOf: ['music', 'looks'] },
      ];
      json['content/rooms/jetty.json'].hotspots[0].interactions[0].when = [
        { stat: 'total', atLeast: { stat: 'music', plus: 1 } },
        { highest: 'looks', among: ['music', 'looks'] },
      ];
    }, '1.22');
    const result = await load(scored).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.stats.map((s) => s.id)).toEqual(['music', 'looks', 'total']);
  });

  it('loads an export of schema 1.24 with a ranking (#403)', async () => {
    const charted = lighthouse((json) => {
      json['content/rankings.json'] = {
        rankings: [{ id: 'charts', name: 'Charts', entries: [{ id: 'me', name: 'Me', player: true, score: [{ when: [{ flag: 'x' }], value: 1 }] }] }],
      };
      json['content/rooms/jetty.json'].hotspots[0].interactions[0].when = [{ rank: 'charts', entry: 'me', atMost: 3 }];
    }, '1.24');
    const result = await load(charted).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(Object.keys(result.game.content.rankings)).toEqual(['charts']);
  });

  it('loads an export of schema 1.26 with a ranking board (#404)', async () => {
    const boarded = lighthouse((json) => {
      json['content/rankings.json'] = {
        rankings: [{ id: 'charts', name: 'Charts', entries: [{ id: 'me', name: 'Me', player: true, score: [{ value: 1 }] }] }],
      };
      Object.assign(json['content/rooms/jetty.json'].hotspots[0], { board: 'charts', size: 5 });
      json['content/rooms/jetty.json'].hotspots[0].interactions[0].effects.push({ showRanking: 'charts' });
    }, '1.26');
    const result = await load(boarded).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.rooms.jetty!.hotspots[0]).toMatchObject({ board: 'charts', size: 5 });
  });

  it('lists a broken file by its file and field', async () => {
    const broken = lighthouse((json) =>
      json['content/rooms/jetty.json'].hotspots[0].interactions.push({
        verb: 'use',
        item: 'no-such-item',
        effects: [{ say: 'Nothing.' }],
      }),
    );
    expect(await load(broken).loaded).toEqual({
      problems: ['content/rooms/jetty.json hotspots[0].interactions[1].item: "no-such-item" is not a known item'],
    });
  });

  it('checks its models against the asset contract', async () => {
    const files = lighthouse();
    files.delete(`${SITE}models/scenes/jetty.glb`);
    const result = await load(files).loaded;
    expect('problems' in result && result.problems.some((p) => p.startsWith('assets/models.json'))).toBe(true);
  });

  it('refuses a manifest on another site', async () => {
    const { fetch, loaded } = load(lighthouse(), 'https://elsewhere.test/bundles/lighthouse/manifest.json');
    expect(await loaded).toEqual({
      problems: ['https://elsewhere.test/bundles/lighthouse/manifest.json: is not on this site'],
    });
    expect(fetch.asked).toEqual([]);
  });

  it('refuses a manifest outside the folder its game names, having fetched only the manifest', async () => {
    const elsewhere = `${SITE}bundles/lamp/manifest.json`;
    const files = lighthouse();
    files.set(elsewhere, files.get(MANIFEST_URL)!);
    const { fetch, loaded } = load(files, elsewhere);
    expect(await loaded).toEqual({
      problems: [`${elsewhere}: the bundle of lighthouse must be at /bundles/lighthouse/manifest.json`],
    });
    expect(fetch.asked).toEqual([elsewhere]);
  });

  it('lists a file it cannot fetch rather than throwing', async () => {
    const files = lighthouse();
    files.delete(new URL('content/items.json', MANIFEST_URL).href);
    expect(await load(files).loaded).toEqual({ problems: ['content/items.json: could not be loaded (404)'] });
  });

  it('lists a file that is not JSON rather than throwing', async () => {
    const files = lighthouse();
    const items = new URL('content/items.json', MANIFEST_URL).href;
    const fetch = fakeFetch(files);
    const notJson = async (input: RequestInfo | URL) =>
      String(input) === items ? new Response('<html>') : fetch(input);
    expect(await loadBundle(new URL(MANIFEST_URL), new URL(SITE), notJson)).toEqual({
      problems: ['content/items.json: is not JSON'],
    });
  });

  it('lists a model path that is not an address rather than throwing', async () => {
    const result = await load(
      lighthouse((json) => (json['assets/models.json'].models[0].model3d.file = 'http://[x.glb')),
    ).loaded;
    expect('problems' in result && result.problems.some((p) => p.includes('model3d.file'))).toBe(true);
  });

  it('fetches no model from another site', async () => {
    const elsewhere = 'https://elsewhere.test/jetty.glb';
    const { fetch, loaded } = load(
      lighthouse((json) => (json['assets/models.json'].models[0].model3d.file = elsewhere)),
    );
    const result = await loaded;
    expect('problems' in result && result.problems.some((p) => p.includes('model3d.file'))).toBe(true);
    expect(fetch.asked).not.toContain(elsewhere);
  });

  it('names its protagonist with its own name', async () => {
    const result = await load(
      lighthouse((json) => {
        json['content/characters.json'].protagonist.name = 'Gull';
        json['content/rooms/jetty.json'].hint = "{protagonist}'s jetty.";
      }),
    ).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.content.protagonist.name).toBe('Gull');
    expect(result.game.content.rooms['jetty' as RoomId]?.hint).toBe("Gull's jetty.");
  });

  it('loads a bundle with valid character sheets listed in its manifest (#524)', async () => {
    const withSheet = lighthouse((json) => {
      json['content/characters.json'].characters = [
        {
          id: 'keeper',
          name: 'Keeper',
          model: 'character/protagonist',
          triggers: [
            {
              id: 'lit-lamp',
              condition: 'the visitor asked to light the lamp',
              when: [{ has: 'lamp' }],
              onFire: [{ effects: [{ reachGoal: 'light' }] }],
              line: 'Light it then.',
            },
          ],
        },
      ];
      json['characters/keeper.json'] = {
        name: 'Keeper',
        sheet: 'You keep the lighthouse.',
        canned: 'Mind the fog.',
        brief: [{ line: 'The lamp is out.', when: [{ not: { goal: 'light' } }] }],
        triggers: [
          {
            id: 'lit-lamp',
            condition: 'the visitor asked to light the lamp',
            when: [{ has: 'lamp' }],
            line: 'Light it then.',
          },
        ],
      };
    });
    const result = await load(withSheet).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(result.game.id).toBe('lighthouse');
  });

  it('refuses a bundle whose character sheet has a malformed when (#524)', async () => {
    const broken = lighthouse((json) => {
      json['content/characters.json'].characters = [{ id: 'keeper', name: 'Keeper', model: 'character/protagonist' }];
      json['characters/keeper.json'] = {
        name: 'Keeper',
        sheet: 'You keep the lighthouse.',
        canned: 'Mind the fog.',
        brief: [{ line: 'The lamp is out.', when: [{ has: 'no-such-item' }] }],
      };
    });
    expect(await load(broken).loaded).toEqual({
      problems: ['characters/keeper.json brief[0].when[0].has: "no-such-item" is not a known item'],
    });
  });

  it('refuses a bundle whose character sheet triggers drift from characters.json (#524)', async () => {
    const broken = lighthouse((json) => {
      json['content/characters.json'].characters = [{ id: 'keeper', name: 'Keeper', model: 'character/protagonist' }];
      json['characters/keeper.json'] = {
        name: 'Keeper',
        sheet: 'You keep the lighthouse.',
        canned: 'Mind the fog.',
        triggers: [{ id: 'ghost-trigger', condition: 'something happens', when: [{ has: 'lamp' }] }],
      };
    });
    expect(await load(broken).loaded).toEqual({
      problems: ['characters/keeper.json triggers[0].id: "ghost-trigger" is not a trigger of "keeper" in content/characters.json'],
    });
  });
});

describe('the built-in game', () => {
  it('is Tune Story, whose saves a Tune Story bundle continues', () => {
    expect(builtInGame()).toMatchObject({ id: 'tune-story', name: 'Tune Story' });
  });

  it("is the one game whose characters' sheets the backend keeps itself", async () => {
    expect(dialogueGame(builtInGame())).toBeNull();
    const result = await load(lighthouse()).loaded;
    if (!('game' in result)) throw new Error(result.problems.join('\n'));
    expect(dialogueGame(result.game)).toBe('lighthouse');
  });
});
