import type { Content, Effect, ModelId } from '../domain';
import type { AssetIssue } from './registry';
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

/**
 * The photos of every `connect` string board's pins (schema 1.66) in the content's rooms and
 * items, and every instant photo item's `photo` (schema 1.98), each a file under public/ (`files`:
 * paths under public/), with the problems: a photo that isn't there.
 */
export function validatePinPictures(content: Content, files: ReadonlySet<string>): AssetIssue[] {
  const issues: AssetIssue[] = [];
  const walk = (effects: readonly Effect[], file: string, at: string) =>
    effects.forEach((effect, e) => {
      if ('prompt' in effect) effect.options.forEach((o, n) => walk(o.effects, file, `${at}[${e}].options[${n}].effects`));
      if (!('connect' in effect)) return;
      effect.connect.forEach((pin, p) => {
        if (pin.picture !== undefined && !files.has(pin.picture)) {
          issues.push({ file, field: `${at}[${e}].connect[${p}].picture`, message: `"${pin.picture}" is not under public/` });
        }
      });
      if (effect.middle && !files.has(effect.middle.picture)) {
        issues.push({ file, field: `${at}[${e}].middle.picture`, message: `"${effect.middle.picture}" is not under public/` });
      }
      if (effect.onSolved) walk(effect.onSolved, file, `${at}[${e}].onSolved`);
    });
  for (const [id, room] of Object.entries(content.rooms)) {
    const file = `content/rooms/${id}.json`;
    room.hotspots.forEach((hotspot, h) =>
      hotspot.interactions.forEach((interaction, i) => walk(interaction.effects, file, `hotspots[${h}].interactions[${i}].effects`)),
    );
    room.onStart?.forEach((reaction, r) => walk(reaction.effects, file, `onStart[${r}].effects`));
  }
  for (const [id, item] of Object.entries(content.items)) {
    if (item.photo !== undefined && !files.has(item.photo)) {
      issues.push({ file: 'content/items.json', field: `items.${id}.photo`, message: `"${item.photo}" is not under public/` });
    }
    item.uses?.forEach((use, u) => walk(use.effects, 'content/items.json', `items.${id}.uses[${u}].effects`));
    item.onUse?.forEach((reaction, r) => walk(reaction.effects, 'content/items.json', `items.${id}.onUse[${r}].effects`));
  }
  return issues;
}
