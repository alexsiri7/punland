import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { asksOneQuestion, type GameState, goalTree, isGoalOpen, isGoalShown, newGame, nextHintOf, openLeafGoals } from '../../../src/domain';
import { GameSession } from '../../../src/app/session';
import { createProgress } from '../../../src/presentation/ui/progress';
import { isPresent, openGoals } from '../../../src/rules';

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

  const interviewing: GameState = {
    ...newGame(content),
    act: '3',
    goals: ['find-out'],
    addedGoals: ['clear-name', 'question-band', 'interview-mariah-carrot'],
  };

  it('is listed and announced as that one goal, never one line for each of them', () => {
    const session = new GameSession(content, interviewing, { save: async () => {} });
    const progress = createProgress(document, session);
    document.body.append(...Object.values(progress).filter((part): part is HTMLElement => part instanceof HTMLElement));
    session.dispatch({ type: 'tick', dtMs: 50 });
    expect(document.body.textContent).toContain(placed('question-band').goal.name);
    expect(document.body.textContent).not.toContain(placed('interview-mariah-carrot').goal.name);
  });

  it('is hinted at only by those the player has been told to ask', () => {
    for (const room of ['pub', 'high-street']) {
      const hint = nextHintOf(content, { ...interviewing, room });
      const other = content.rooms[room]!.hotspots.find((h) => hint?.target?.kind === 'hotspot' && h.id === hint.target.id);
      const entity = other && 'entity' in other.target ? other.target.entity : undefined;
      expect(['frank-sinatrout', 'elvis-parsley', 'ozzy-owlsbourne', 'bob-marrow']).not.toContain(entity);
    }
  });
});

describe("Bark's fan", () => {
  // The cutscene calls her up on stage, so she has to be in the room when it starts.
  it("is in the crowd for Bark's show in Act 3", () => {
    const radish = content.rooms['holding-pen']!.hotspots.find((h) => h.id === 'fan-radish')!;
    const before: GameState = { ...newGame(content), act: '3', room: 'holding-pen' };
    expect(isPresent(content, before, radish)).toBe(false);
    expect(isPresent(content, { ...before, flags: { ...before.flags, 'bark-on-stage': true } }, radish)).toBe(true);
  });
});
