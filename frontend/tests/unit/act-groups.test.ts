import { describe, expect, it } from 'vitest';
import { actGroups } from '../../src/domain';

// Scenes spec, "Dev mode's lists by act": which acts an item or a place is of, from the content.

const act = (id: string, name = id) => ({ id, name, goals: [] }) as never;

describe('acts', () => {
  it('takes acts of one number as one, with those that lead up to it', () => {
    expect(actGroups([act('arrive'), act('1'), act('2'), act('2-star'), act('coda', 'Coda')])).toEqual([
      { id: '1', name: 'Act 1', acts: ['arrive', '1'] },
      { id: '2', name: 'Act 2', acts: ['2', '2-star'] },
      { id: 'coda', name: 'Coda', acts: ['coda'] },
    ]);
  });
});
