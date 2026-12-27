import { BoxGeometry, DoubleSide, Mesh, MeshBasicMaterial, Vector3 } from 'three';
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest';
import { startState } from '../../src/app/draft';
import { loadContent } from '../../src/content';
import { Stage } from './stage';

// The staging check catches what it is there for: each fault planted in a good shot, and none without.

const content = loadContent();

beforeAll(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date', 'performance', 'requestAnimationFrame', 'cancelAnimationFrame'] });
});
afterAll(() => vi.useRealTimers());

/** In a chat with a crow in the pub, the close-up up. */
async function chatting(): Promise<Stage> {
  const start = startState(content, { act: '1', room: 'pub' });
  if ('problem' in start) throw new Error(start.problem);
  const stage = await Stage.open(content, start.state);
  await stage.settle(90_000);
  stage.do({ type: 'activate', hotspot: 'second-crow' });
  for (let n = 0; stage.room!.closeUpOn === null && n < 400; n++) await stage.step();
  await stage.run(2000);
  return stage;
}
const kinds = (stage: Stage) => new Set([...stage.faults.values()].map((f) => f.kind));
const box = (size: number, at: Vector3) => {
  const mesh = new Mesh(new BoxGeometry(size, size, size), new MeshBasicMaterial({ side: DoubleSide }));
  mesh.position.copy(at);
  return mesh;
};

describe('the staging check', () => {
  it('finds nothing wrong in a good chat', async () => {
    const stage = await chatting();
    expect(stage.room!.closeUpOn).toBe('second-crow');
    await stage.run(3000);
    expect([...stage.faults.values()]).toEqual([]);
    stage.close();
  });

  it('sees a camera standing in something', async () => {
    const stage = await chatting();
    const eye = stage.room!.view.getWorldPosition(new Vector3());
    stage.room!.model!.add(box(0.05, eye));
    await stage.run(3000);
    expect(kinds(stage)).toContain('camera-inside');
    stage.close();
  });

  it('sees a camera move go through something', async () => {
    const stage = await chatting();
    const { room } = stage;
    const from = room!.view.getWorldPosition(new Vector3());
    // Where the zoom goes, then the same zoom with a wall across its way.
    stage.renderer.setZoom('stairs');
    await stage.run(3000);
    const to = room!.view.getWorldPosition(new Vector3());
    expect(to.distanceTo(from)).toBeGreaterThan(1);
    stage.renderer.setZoom(null);
    await stage.run(3000);
    stage.faults.clear();
    room!.model!.add(box(0.8, from.clone().lerp(to, 0.5)));
    await stage.run(1500);
    stage.renderer.setZoom('stairs');
    await stage.run(3000);
    expect(kinds(stage)).toContain('camera-through');
    stage.close();
  });

  it('sees a face something stands before', async () => {
    const stage = await chatting();
    const room = stage.room!;
    const crow = room.entities.get('second-crow')!;
    const face = room.eyesOf(crow, room.turnedHead(crow));
    room.model!.add(box(0.4, face.lerp(room.view.getWorldPosition(new Vector3()), 0.4)));
    await stage.run(4000);
    expect(kinds(stage)).toContain('face-hidden');
    stage.close();
  });

  it('sees a character that looks away from the one it talks with', async () => {
    const stage = await chatting();
    const id = 'second-crow';
    // Told every frame to look at somebody else, as one at a table once was.
    for (let n = 0; n < 80; n++) {
      stage.renderer.glance(id, 'third-crow');
      await stage.step();
    }
    expect(kinds(stage)).toContain('character-looks-away');
    stage.close();
  });
});
