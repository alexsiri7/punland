/**
 * Where a model's file must be: the asset contract's location rule (docs/ARCHITECTURE.md,
 * section 8), on its own, with no file read. assets/validate.ts checks the registry with it, and
 * Annie, which runs Punland's content validator, checks the models it exports with the same rule,
 * so a model Annie lets through is never one the game refuses.
 */

/** The kinds of model there are. */
export type ModelFileKind = 'scene' | 'character' | 'object';

/** What the rule needs of a model: its id, its kind, its file and whether it is still a placeholder. */
export interface ModelFileEntry {
  id: string;
  kind: ModelFileKind;
  file: string;
  placeholder: boolean;
}

/** The file a model's id gives it: models/<kind>s/<name>.glb for the id <kind>/<name>. */
export function modelFileFor(kind: ModelFileKind, id: string): string {
  return `models/${kind}s/${id.slice(`${kind}/`.length)}.glb`;
}

/** The shared stand-in a placeholder of `kind` may use until its own file exists. */
export function standInFor(kind: ModelFileKind): string {
  return `models/${kind}s/placeholder.glb`;
}

/**
 * Why `entry`'s file breaks the location rule, or null when it keeps it: the id is
 * <kind>/<lowercase-kebab-case>, and the file is the one the id gives it, or, while the model is
 * a placeholder, its kind's shared stand-in. Any other file, another model's included, is refused.
 */
export function modelFileProblem(entry: ModelFileEntry): string | null {
  const { id, kind, file, placeholder } = entry;
  const name = id.slice(`${kind}/`.length);
  if (!id.startsWith(`${kind}/`) || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(name)) {
    return `has no file name: the id must be ${kind}/<lowercase-kebab-case>`;
  }
  const expected = modelFileFor(kind, id);
  const standIn = standInFor(kind);
  if (file === expected || (placeholder && file === standIn)) return null;
  const or = placeholder ? `, or "${standIn}" while a placeholder` : '';
  return `must be "${expected}", after the model id${or}`;
}
