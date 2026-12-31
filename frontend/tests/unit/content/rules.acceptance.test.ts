// @vitest-environment node
// No DOM in this file: the rules must play the game without a renderer or a document.
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, load, play } from '../support/modules';
import { goalIn, having, hotspotIn, lineAt, nonEmpty, triggerIn } from './files';

// Acceptance tests for openspec/specs/architecture/spec.md, requirement "Rules as commands and
// events". The commands and events are in docs/ARCHITECTURE.md, section 4.

const story = loadContent();
// The Song Master lets nobody up without cheese: the first buzz sends the cat looking for some.
const NO_CHEESE = lineAt(having(hotspotIn(story, 'high-street', 'intercom').interactions, { set: 'sm-wants-cheese' }), -1);
const SHERYL_AGREES = lineAt(hotspotIn(story, 'pub', 'sheryl-caw').interactions.find((i) => i.item === 'guitar'), 0);
const MAP_NO_USE = nonEmpty(story.items.map?.noUse, 'noUse on item map');
const SHERYL_TURNS_IT_DOWN = nonEmpty(triggerIn(story, 'sheryl-caw', 'saw-broken-guitar').line, 'line on sheryl-caw/saw-broken-guitar');
const FIRST_SHOW = lineAt(goalIn(story, 'play-crows').onReach, 0);

async function newGame() {
  const { loadContent } = await load('content');
  const { newGame } = await load('domain');
  const content = loadContent();
  return { content, state: newGame(content) };
}

const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const select = (item: string): Command => ({ type: 'select', item });
const leave: Command = { type: 'leave' };
const useMap: Command = { type: 'useItem', item: 'map' };

describe('Rules as commands and events', () => {
  // Requirement: Rules as commands and events. Every player action is a command the rules apply
  // to the game state, giving the new state and events, without a renderer or the DOM.
  it('Playing without a renderer', async () => {
    const { content, state } = await newGame();
    const played = await play(content, state, [
      activate('map-stand'),
      select('map'),
      activate('cop'),
      // The way out opens the map: outdoor places are reached only through it.
      activate('road'),
      activate('pub'),
      activate('door'),
      // Each crow's talk opens a conversation, left before the next.
      activate('sheryl-caw'),
      leave,
      activate('second-crow'),
      leave,
      activate('third-crow'),
      leave,
      activate('door'),
      useMap,
      activate('high-street'),
      activate('co-op-door'),
      activate('lesson-flyer'),
      activate('door'),
      activate('intercom'),
    ]);
    expect(played.state.room).toBe('high-street');
    expect(played.state.inventory.carried).toContain('lesson-flyer');
    expect(played.state.flags).toMatchObject({ 'crows-marked': true, 'sm-wants-cheese': true });
    expect(played.events).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ type: 'roomChanged', room: 'map' }),
        expect.objectContaining({ type: 'roomChanged', room: 'co-op' }),
        expect.objectContaining({ type: 'pickedUp', item: 'lesson-flyer', hotspot: 'lesson-flyer' }),
        expect.objectContaining({ type: 'said', line: NO_CHEESE }),
      ]),
    );
  });

  // Requirement: Rules as commands and events. Using an item on a hotspot gives the hotspot's
  // response when it accepts the item, and the item's refusal (`noUse`) when it does not.
  it('Use X on Y', async () => {
    const { content, state } = await newGame();
    const inPub = { ...state, room: 'pub', act: '1', inventory: { carried: ['broken-guitar', 'guitar', 'map'], pickedUp: [] } };
    // An item nothing takes opens her chat on it (dialogue spec, "Showing a character an item").
    const shown = await play(content, inPub, [select('map'), activate('sheryl-caw')]);
    expect(shown.events).toContainEqual(expect.objectContaining({ type: 'chatStarted', character: 'sheryl-caw' }));
    // Her chat in Act 1 is a written one: the map isn't kept for the next talk.
    expect(shown.state.showing).toBeUndefined();
    expect(shown.events.some((e) => e.type === 'said' && e.line === MAP_NO_USE)).toBe(false);
    // The broken guitar sets off her trigger without the AI (dialogue spec, "Triggers without the AI").
    const turnedDown = await play(content, inPub, [select('broken-guitar'), activate('sheryl-caw')]);
    expect(turnedDown.events).toContainEqual(expect.objectContaining({ type: 'said', line: SHERYL_TURNS_IT_DOWN }));
    expect(turnedDown.events).toContainEqual({ type: 'goalAdded', goal: 'fix-guitar' });
    const accepted = await play(content, inPub, [select('guitar'), activate('sheryl-caw')]);
    expect(accepted.events).toContainEqual(expect.objectContaining({ type: 'said', line: SHERYL_AGREES }));
    expect(accepted.state.goals).toEqual(['working-guitar']);
  });

  // Requirement (progress spec): Act 1: the first show, scenario "The first show". Whichever crow
  // agrees last, Act 1 ends with the cat's first show and Act 2 starts; here the guitar comes last.
  it('The first show, with the working guitar last', async () => {
    const { content, state } = await newGame();
    const inPub = {
      ...state,
      room: 'pub',
      act: '1',
      // Every goal of the tree but the working guitar, each parent after its children.
      goals: ['arrival', 'go-crows', 'meet-crows', 'fix-guitar', 'own-song', 'convince-edgar', 'lives-here', 'convince-russell'],
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
      inventory: { carried: ['guitar', 'own-song'], pickedUp: [] },
      // The dog has already sung first: the Holding Pen's cutscene, which plays on walking in, is over.
      flags: { 'dog-sang-first': true },
    };
    const played = await play(content, inPub, [
      select('guitar'),
      activate('sheryl-caw'),
      select('own-song'),
      activate('stage'),
    ]);
    expect(played.events).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ type: 'said', line: SHERYL_AGREES }),
        expect.objectContaining({ type: 'said', line: FIRST_SHOW }),
        expect.objectContaining({ type: 'actStarted', act: '2' }),
      ]),
    );
    // The first show wins no followers: there is no page to follow yet (it starts at 0).
    expect(played.state.stats.followers).toBe(state.stats.followers);
    expect(played.state.act).toBe('2');
  });
});
