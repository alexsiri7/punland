import {
  Box3,
  BoxGeometry,
  DirectionalLight,
  Group,
  HemisphereLight,
  Mesh,
  MeshToonMaterial,
  type Object3D,
  type PerspectiveCamera,
  type Scene,
  Vector3,
} from 'three';
import { describe, expect, it, vi } from 'vitest';
import type { ModelId } from '../../src/domain';
import { frameModel, type ThumbnailFactory, Thumbnails } from '../../src/presentation/three3d/thumbnail';

function prop(width: number, height: number, depth: number): Object3D {
  const mesh = new Mesh(new BoxGeometry(width, height, depth), new MeshToonMaterial());
  mesh.position.y = height / 2;
  const root = new Group();
  root.add(mesh);
  return root;
}

describe('the 3D thumbnail renderer', () => {
  it('renders each model once per size, caches concurrent and repeat calls, and lights the scene', async () => {
    let seenScene: Scene | null = null;
    let seenCamera: PerspectiveCamera | null = null;
    let seenSize = 0;
    let renderCount = 0;
    let disposed = false;
    const factory: ThumbnailFactory = {
      render(scene, camera, size) {
        renderCount += 1;
        seenScene = scene;
        seenCamera = camera;
        seenSize = size;
        expect(scene.background).toBeNull();
        expect(scene.children.some((c) => c instanceof HemisphereLight)).toBe(true);
        expect(scene.children.some((c) => c instanceof DirectionalLight)).toBe(true);
        return `data:image/png;base64,thumb-${renderCount}-${size}`;
      },
      dispose() {
        disposed = true;
      },
    };
    const instance = vi.fn(async (id: ModelId) => (id === 'object/guitar' ? prop(0.26, 0.85, 0.08) : null));
    const thumbnails = new Thumbnails({ instance }, () => document, factory);

    // Concurrent calls for the same model & size share one promise and render once.
    const [first, second] = await Promise.all([
      thumbnails.render('object/guitar', 128),
      thumbnails.render('object/guitar', 128),
    ]);
    expect(first).toBe('data:image/png;base64,thumb-1-128');
    expect(second).toBe(first);
    expect(instance).toHaveBeenCalledTimes(1);
    expect(renderCount).toBe(1);
    expect(seenSize).toBe(128);
    expect(seenCamera).not.toBeNull();
    // The model copy is detached from the temporary scene after rendering.
    expect(seenScene!.children.filter((c) => c instanceof Group)).toHaveLength(0);

    // A different size renders a separate cached entry.
    const small = await thumbnails.render('object/guitar', 64);
    expect(small).toBe('data:image/png;base64,thumb-2-64');
    expect(renderCount).toBe(2);

    // A missing model resolves to null without calling the WebGL factory.
    await expect(thumbnails.render('object/missing', 128)).resolves.toBeNull();
    expect(renderCount).toBe(2);

    thumbnails.dispose();
    expect(disposed).toBe(true);
    await expect(thumbnails.render('object/guitar', 128)).resolves.toBeNull();
  });

  it('returns null when WebGL is unavailable', async () => {
    const instance = vi.fn(async () => prop(0.2, 0.2, 0.2));
    const thumbnails = new Thumbnails({ instance }, () => null);
    await expect(thumbnails.render('object/map', 128)).resolves.toBeNull();
  });

  it.each<{ label: string; size: readonly [number, number, number] }>([
    { label: 'upright guitar', size: [0.264, 0.846, 0.08] },
    { label: 'flat song sheet', size: [0.207, 0.037, 0.26] },
    { label: 'wide master song', size: [0.344, 0.073, 0.102] },
  ])('frames a $label cleanly inside the square camera from a three-quarter angle', ({ size }) => {
    const model = prop(...size);
    const camera = frameModel(model);
    expect(camera).not.toBeNull();
    const box = new Box3().setFromObject(model);
    const center = box.getCenter(new Vector3());

    // Camera is front (+Z), slightly left (-X), and above (+Y) the model's center.
    expect(camera!.position.x).toBeLessThan(center.x);
    expect(camera!.position.y).toBeGreaterThan(center.y);
    expect(camera!.position.z).toBeGreaterThan(center.z);
    expect(camera!.aspect).toBe(1);

    // Every corner of the bounding box projects strictly within the square viewport [-1, 1].
    const corner = new Vector3();
    let maxExtent = 0;
    for (const x of [box.min.x, box.max.x]) {
      for (const y of [box.min.y, box.max.y]) {
        for (const z of [box.min.z, box.max.z]) {
          corner.set(x, y, z).project(camera!);
          expect(Math.abs(corner.x)).toBeLessThan(1);
          expect(Math.abs(corner.y)).toBeLessThan(1);
          expect(corner.z).toBeGreaterThan(-1);
          expect(corner.z).toBeLessThan(1);
          maxExtent = Math.max(maxExtent, Math.abs(corner.x), Math.abs(corner.y));
        }
      }
    }
    // The prop fills a healthy portion of the tile rather than looking tiny.
    expect(maxExtent).toBeGreaterThan(0.6);
  });

  it('returns null when framing an empty model', () => {
    expect(frameModel(new Group())).toBeNull();
  });
});
