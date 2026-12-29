import { describe, expect, it } from 'vitest';
import { picturesOf } from '../../../src/assets/pictures';
import { loadContent } from '../../../src/content';

// The picture view (presentation/ui/picture.ts) and the picture registry (assets/pictures.ts):
// a zoom on the Wall of Fame opens its band pictures, one per line, until the zoom ends or the
// player leaves it.

describe('the picture registry', () => {
  it("is reached by the pub's Wall of Fame: its look zooms on it and zooms out again", () => {
    const fame = loadContent().rooms.pub!.hotspots.find((h) => h.id === 'fame')!;
    expect(fame.target).toEqual({ node: 'fame' });
    const effects = fame.interactions.find((i) => i.verb === 'look')!.effects;
    expect(effects[0]).toEqual({ zoom: 'fame' });
    expect(effects.at(-1)).toEqual({ zoomOut: true });
    expect(effects.filter((e) => 'say' in e).length).toBe(picturesOf('scene/pub' as never, 'fame').length);
  });
});
