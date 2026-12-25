// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { asksOneQuestion, type GameState, goalTree, isGoalOpen, isGoalShown, newGame, openLeafGoals } from '../../src/domain';
import { openGoals } from '../../src/rules';

const content = loadContent();
const act3 = content.acts.find((a) => a.id === '3')!;
const placed = (id: string) => goalTree(act3).find((p) => p.goal.id === id)!;

describe('A goal reached before all its children', () => {
  // Requirement: Goals as a tree (progress spec). Two of the band are enough: nobody has to ask the others.
  const asking: GameState = {
    ...newGame(content),
    act: '3',
    goals: ['interview-bob-marrow'],
    addedGoals: ['clear-name', 'question-band', 'interview-bob-marrow', 'interview-ozzy-owlsbourne'],
  };
  const enough: GameState = { ...asking, goals: [...asking.goals, 'question-band'] };

  it('leaves the rest of them neither to do nor to ask about', () => {
    const owl = placed('interview-ozzy-owlsbourne');
    expect(isGoalOpen(asking, owl)).toBe(true);
    expect(openGoals(content, asking).map((g) => g.id)).toContain('interview-ozzy-owlsbourne');
    expect(isGoalShown(enough, owl)).toBe(true);
    expect(isGoalOpen(enough, owl)).toBe(false);
    expect(openGoals(content, enough).map((g) => g.id)).not.toContain('interview-ozzy-owlsbourne');
  });
});

describe('One question put to several characters', () => {
  // Requirement: Goals as a tree (progress spec). The band's interviews are one goal to the player, not eight.
  it('counts as the one goal above them, which the player can still ask each of them about', () => {
    const band = placed('question-band');
    expect(asksOneQuestion(band.goal)).toBe(true);
    const state: GameState = {
      ...newGame(content),
      act: '3',
      goals: ['find-out'],
      addedGoals: ['clear-name', 'question-band', 'interview-bob-marrow', 'interview-ozzy-owlsbourne'],
    };
    expect(openLeafGoals(act3, state).map((g) => g.id)).toEqual(expect.arrayContaining(['question-band']));
    expect(openLeafGoals(act3, state).map((g) => g.id)).not.toContain('interview-bob-marrow');
    expect(openGoals(content, state).map((g) => g.id)).toContain('interview-bob-marrow');
  });

  it('leaves every other goal with children listed as it was', () => {
    const others = content.acts.flatMap((a) => goalTree(a)).filter(({ goal }) => asksOneQuestion(goal));
    expect(others.map(({ goal }) => goal.id)).toEqual(['question-band']);
  });
});
