import type { ModelId } from '../domain';
import file from './pictures.json';

/**
 * The picture registry: full-screen pictures of a part of a scene, such as the band photos on The
 * Three Crows' Wall of Fame. A `zoom` on a hotspot whose target is that part of the scene (its
 * `hit_<node>`) opens them in the picture view (presentation/ui/picture.ts) instead of only moving
 * the camera in, one picture for each line said while it is open, in order. Like the model
 * registry, it holds no logic: only which image files show a scene's node.
 *
 * Pictures are WebP files under public/pictures/<room>/, at most 2048 px on the long side.
 */

export const PICTURES_FILE = 'assets/pictures.json';

export interface PictureSet {
  /** The scene model the pictures belong to, e.g. `scene/pub`. */
  scene: ModelId;
  /** The scene's node, as a hotspot's `{ node }` target names it, e.g. `fame`. */
  node: string;
  /** Each picture's path under public/, shown in this order. */
  files: string[];
}

/** The picture sets in `json` (pictures.json, parsed), with the problems in its shape. */
export function readPictures(json: unknown): { sets: PictureSet[]; problems: string[] } {
  const problems: string[] = [];
  const sets: PictureSet[] = [];
  const list = typeof json === 'object' && json !== null ? (json as { pictures?: unknown }).pictures : undefined;
  if (!Array.isArray(list)) return { sets, problems: ['pictures: must be a list'] };
  for (const [i, entry] of list.entries()) {
    const at = `pictures[${i}]`;
    const { scene, node, files } = (typeof entry === 'object' && entry !== null ? entry : {}) as Record<string, unknown>;
    if (typeof scene !== 'string' || !scene.startsWith('scene/')) problems.push(`${at}.scene: must be a scene model id`);
    if (typeof node !== 'string' || !/^[a-z0-9-]+$/.test(node)) problems.push(`${at}.node: must be a node name`);
    const paths = Array.isArray(files) ? files : [];
    if (paths.length === 0) problems.push(`${at}.files: must list at least one picture`);
    for (const [j, path] of paths.entries()) {
      if (typeof path !== 'string' || !/^pictures\/[a-z0-9-]+\/[a-z0-9-]+\.webp$/.test(path)) {
        problems.push(`${at}.files[${j}]: must be the path of a .webp under public/pictures/`);
      }
    }
    if (sets.some((s) => s.scene === scene && s.node === node)) problems.push(`${at}: another set has this scene and node`);
    sets.push({ scene: scene as ModelId, node: node as string, files: paths as string[] });
  }
  return { sets, problems };
}

const { sets, problems } = readPictures(file);
if (problems.length > 0) throw new Error(`The picture registry doesn't hold together:\n  ${problems.join('\n  ')}`);

/** The pictures of the scene's node, in order; none when it has none. */
export function picturesOf(scene: ModelId, node: string): readonly string[] {
  return sets.find((s) => s.scene === scene && s.node === node)?.files ?? [];
}
