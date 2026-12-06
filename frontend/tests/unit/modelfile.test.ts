import { describe, expect, it } from 'vitest';
import { modelFileProblem } from '../../src/domain';

// The asset contract's location rule on its own (docs/ARCHITECTURE.md, section 8), which Annie
// runs on the models it exports so the game never refuses one.
describe('modelFileProblem', () => {
  const pidge = { id: 'character/pidge-hilton', kind: 'character' as const };

  it('takes the file the id gives the model', () => {
    expect(modelFileProblem({ ...pidge, file: 'models/characters/pidge-hilton.glb', placeholder: false })).toBeNull();
  });

  it("takes the kind's stand-in while the model is a placeholder", () => {
    expect(modelFileProblem({ ...pidge, file: 'models/characters/placeholder.glb', placeholder: true })).toBeNull();
  });

  it("refuses another model's file, even for a placeholder", () => {
    expect(modelFileProblem({ ...pidge, file: 'models/characters/crow.glb', placeholder: true })).toBe(
      'must be "models/characters/pidge-hilton.glb", after the model id, or "models/characters/placeholder.glb" while a placeholder',
    );
  });

  it('refuses the stand-in once the model is final', () => {
    expect(modelFileProblem({ ...pidge, file: 'models/characters/placeholder.glb', placeholder: false })).toBe(
      'must be "models/characters/pidge-hilton.glb", after the model id',
    );
  });

  it('refuses an id that is not <kind>/<lowercase-kebab-case>', () => {
    expect(modelFileProblem({ id: 'object/Amps', kind: 'object', file: 'models/objects/Amps.glb', placeholder: false })).toBe(
      'has no file name: the id must be object/<lowercase-kebab-case>',
    );
  });
});
