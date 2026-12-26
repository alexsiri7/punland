import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { GOAL_ICONS, goalTree } from '../../../src/domain';
import { GOAL_ICON_PATHS, goalIconOf } from '../../../src/presentation/ui/goalIcons';
import { contentFiles } from './files';

describe('goal icon resolution', () => {
  it('maps every goal in Tune Story acts.json to a specific visual icon', () => {
    const content = loadContent(contentFiles);
    const allGoals = content.acts.flatMap((act) => goalTree(act).map(({ goal }) => goal));
    expect(allGoals.length).toBeGreaterThan(30);

    for (const goal of allGoals) {
      const icon = goalIconOf(goal);
      expect(GOAL_ICONS).toContain(icon);
      expect(GOAL_ICON_PATHS[icon]).toBeTruthy();
      expect(icon, `goal "${goal.id}" ("${goal.name}") fell back to generic flag`).not.toBe('flag');
    }

    const byId = new Map(allGoals.map((g) => [g.id as string, g]));
    expect(goalIconOf(byId.get('arrive-punland')!)).toBe('map');
    expect(goalIconOf(byId.get('ask-around')!)).toBe('ask');
    expect(goalIconOf(byId.get('reach-crows')!)).toBe('map');
    expect(goalIconOf(byId.get('become-star')!)).toBe('star');
    expect(goalIconOf(byId.get('fix-guitar')!)).toBe('guitar');
    expect(goalIconOf(byId.get('own-song')!)).toBe('music');
    expect(goalIconOf(byId.get('first-show')!)).toBe('stage');
    expect(goalIconOf(byId.get('meet-crows')!)).toBe('chat');
    expect(goalIconOf(byId.get('connect-amps')!)).toBe('gear');
    expect(goalIconOf(byId.get('get-address')!)).toBe('key');
    expect(goalIconOf(byId.get('recruit-one')!)).toBe('band');
    expect(goalIconOf(byId.get('make-page')!)).toBe('online');
    expect(goalIconOf(byId.get('top-charts')!)).toBe('star');
    expect(goalIconOf(byId.get('find-suspect')!)).toBe('clue');
    expect(goalIconOf(byId.get('find-motive')!)).toBe('clue');
    expect(goalIconOf(byId.get('get-pass')!)).toBe('ticket');
    expect(goalIconOf(byId.get('get-together')!)).toBe('heart');
  });
});
