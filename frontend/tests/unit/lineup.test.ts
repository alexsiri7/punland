// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, readContent } from '../../src/content';
import { type Content, type GameEvent, type GameState, lineupOf, newGame, sayList, withLineup } from '../../src/domain';
import { apply } from '../../src/rules';
import { files } from './fixtures/content';

// The night's bill: `{lineup:<ranking>}` in a line reads as the acts on after the player, such as
// the MC's "Don't go! Next up, {lineup:charts}!" after a weekly show.

/** Six acts round the player: the dog always 50 ahead of the player, until the flag. */
const CHARTS = {
  id: 'charts',
  name: 'Charts',
  entries: [
    { id: 'queen', name: 'The Queen Bees', score: [{ value: 900 }] },
    { id: 'hum', name: 'The Hum', score: [{ value: 600 }] },
    { id: 'dog', name: 'Bark', score: [{ when: [{ flag: 'gone' }], value: 0 }, { value: { stat: 'fame', plus: 50 } }] },
    { id: 'paws', name: '{band}', player: true, score: [{ value: { stat: 'fame' } }] },
    { id: 'kale', name: 'Kale', score: [{ value: 300 }] },
    { id: 'pip', name: 'Pip', score: [{ value: 100 }] },
  ],
};

function storyFiles(line = "Don't go! Next up, {lineup:charts}!"): Record<string, any> {
  const copy: Record<string, any> = structuredClone(files);
  copy['content/rankings.json'] = { rankings: [CHARTS] };
  const street = copy['content/rooms/street.json'];
  street.hotspots = street.hotspots.map((h: { id: string }) =>
    h.id === 'sign' ? { ...h, interactions: [{ verb: 'look', effects: [{ say: line }] }] } : h,
  );
  return copy;
}

const content: Content = loadContent(storyFiles());
const at = (fame: number, flags: Record<string, boolean> = {}): GameState => ({ ...newGame(content), stats: { fame, skill: 1 }, flags });
const names = (state: GameState) => lineupOf(content, state, 'charts').map((p) => p.name);

function lookAtSign(state: GameState): string[] {
  let step = apply(content, state, { type: 'activate', hotspot: 'sign' });
  const events: GameEvent[] = [...step.events];
  while (step.state.walk || step.state.cue) {
    step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
}

describe('lineupOf', () => {
  it('names the three acts nearest above the player, the biggest last', () => {
    // Chart: queen 900, hum 600, dog 250, paws 200, kale 300 -> kale above paws too.
    expect(names(at(200))).toEqual(['Bark', 'Kale', 'The Hum']);
  });

  it('tops up with the acts below the player near the top of the chart', () => {
    // queen 900, dog 850, paws 800, hum 600, kale 300, pip 100
    expect(names(at(800))).toEqual(['The Hum', 'Bark', 'The Queen Bees']);
    // paws first: the three nearest below, the smallest first.
    expect(names(at(2000, { gone: true }))).toEqual(['Kale', 'The Hum', 'The Queen Bees']);
  });

  it('never names the player', () => {
    for (const fame of [0, 250, 650, 5000]) expect(names(at(fame))).not.toContain('{band}');
  });

  it('is empty for a ranking the game lacks', () => {
    expect(lineupOf(content, at(0), 'nope')).toEqual([]);
  });
});

describe('{lineup:<ranking>} in a line', () => {
  // Requirement: The night's bill — Scenario: Next up after the show
  it('reads as the acts on after the player, said as a list', () => {
    expect(lookAtSign(at(200))).toEqual(["Don't go! Next up, Bark, Kale and The Hum!"]);
  });

  // Requirement: The night's bill — Scenario: Near the top of the charts
  it('follows the chart as it changes', () => {
    expect(lookAtSign(at(800))).toEqual(["Don't go! Next up, The Hum, Bark and The Queen Bees!"]);
  });

  it('leaves other text alone', () => {
    expect(withLineup(content, at(0), 'No bill here.')).toBe('No bill here.');
  });

  it('refuses a {lineup:<id>} that names no ranking', () => {
    const result = readContent(storyFiles('Next up, {lineup:nope}!'));
    expect(result.content).toBeNull();
    expect(result.issues).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/street.json', message: '{lineup:nope} names no ranking of the game' }),
    );
  });
});

describe('sayList', () => {
  it('joins names as said', () => {
    expect(sayList([])).toBe('');
    expect(sayList(['A'])).toBe('A');
    expect(sayList(['A', 'B'])).toBe('A and B');
    expect(sayList(['A', 'B', 'C'])).toBe('A, B and C');
    expect(sayList(['Ozzy', 'Elvis and the Garnishes', 'Kurt'])).toBe('Ozzy, Elvis and the Garnishes, then Kurt');
  });
});
