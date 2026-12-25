import {
  type Content,
  eachPatrolStop,
  type Effect,
  type FloorPoint,
  heldOf,
  isPatrolPool,
  type ModelId,
  modelFileProblem,
  eachEffect,
  type PatrolStop,
  placeFills,
  type PlaceFills,
  type Room,
  seatPlace,
  servicePointAt,
  servicePointFaces,
  servicePointPlace,
  serviceTableAt,
  serviceTableFaces,
  serviceTablePlace,
} from '../domain';
import { checkModel, offFloor } from './contract';
import { eachNonRoomEffect } from './effects';
import { type Glb, readGlb } from './glb';
import { type AssetIssue, MODELS_FILE, type Model, type ModelKind, type Registry, readRegistry } from './registry';

/**
 * The registry checked against the content and the model files (docs/ARCHITECTURE.md, section 6).
 * The unit tests run it over the built-in game's models; a bundle's are checked as it loads
 * (app/games.ts), which fetches its model files to do so.
 */

/** A room's scene, by the names of its nodes, and what can stand on its places. */
interface RoomScene {
  nodes: ReadonlySet<string>;
  fills: PlaceFills;
}

/** The model files under public/ (models/<kind>/<id>.glb), by path. */
export type ModelFiles = Readonly<Record<string, Uint8Array>>;

/**
 * Every problem in models.json (`json`, parsed) and in how `content` uses it: every model id in
 * the content is in the registry with the right kind, and every `model3d` file is in `files`, at
 * the path its id gives it, and follows the asset contract (contract.ts); a broken rule is
 * reported with the rule in the field. A room's scene file has a `hit_<node>` node for each of
 * its `node` hotspots, and every floor point of the room (its floor, start, walk-to and entity
 * points, where its characters look, and the exits into it) is on the file's `floor`: straight down at it in a room in
 * metres, and seen from its `cam_main` in one in scene pixels. A model is
 * named by its id in a field, e.g. `models[id=scene/opening].model3d.file`.
 */
export function validateAssets(json: unknown, content: Content, files: ModelFiles): AssetIssue[] {
  const { registry, issues } = readRegistry(json);
  const model = (id: ModelId, kind: ModelKind, file: string, field: string): Model | undefined => {
    const entry = Object.hasOwn(registry, id) ? registry[id] : undefined;
    if (!entry) issues.push({ file, field, message: `"${id}" is not in the model registry` });
    else if (entry.kind !== kind) issues.push({ file, field, message: `"${id}" is a ${entry.kind}, not a ${kind}` });
    return entry?.kind === kind ? entry : undefined;
  };

  model(content.protagonist.model, 'character', 'content/characters.json', 'protagonist.model');
  for (const { id, model: modelId } of Object.values(content.characters)) {
    model(modelId, 'character', 'content/characters.json', `characters[id=${id}].model`);
  }
  for (const { id, model: modelId } of Object.values(content.objects)) {
    model(modelId, 'object', 'content/objects.json', `objects[id=${id}].model`);
  }
  for (const [id, item] of Object.entries(content.items)) {
    if (item.model !== undefined) model(item.model, 'object', 'content/items.json', `items.${id}.model`);
  }
  for (const [id, item] of Object.entries(content.knowledge)) {
    if (item.memory === undefined) continue;
    const entry = Object.hasOwn(registry, item.memory.model) ? registry[item.memory.model] : undefined;
    const field = `knowledge[id=${id}].memory.model`;
    if (!entry) issues.push({ file: 'content/knowledge.json', field, message: `"${item.memory.model}" is not in the model registry` });
    else if (entry.kind !== 'object' && entry.kind !== 'character') {
      issues.push({ file: 'content/knowledge.json', field, message: `"${item.memory.model}" is a ${entry.kind}, not a character or object` });
    }
  }

  const objectStates = new Map<string, { states: Set<string>; file: string } | null>();
  const scenes: RoomScene[] = [];
  for (const [id, room] of Object.entries(content.rooms)) {
    const scene = model(room.model, 'scene', `content/rooms/${id}.json`, 'model');
    const glb = scene && glbFile(scene.model3d.file, files);
    if (!scene || !glb) continue;
    issues.push(...sceneIssues(id, room, content, glb, `public/${scene.model3d.file}`, registry, files, objectStates));
    scenes.push({ nodes: new Set(glb.nodes.map((node) => node.name)), fills: placeFills(room) });
  }
  // With a scene unread (its own problem above), a seat or a place could be in it.
  const everyScene = scenes.length === Object.keys(content.rooms).length ? scenes : null;
  issues.push(...nonRoomIssues(content, everyScene, registry, files, objectStates));

  for (const entry of Object.values(registry)) issues.push(...modelFileIssues(entry, files));
  return issues;
}

/**
 * The contract's location rule (domain/modelfile.ts, which Annie runs too): models/<kind>s/<id>.glb
 * for the entry <kind>/<id>, in lowercase kebab-case, or, while a placeholder, its kind's shared
 * stand-in, models/<kind>s/placeholder.glb (the crate), so a model asked for in Annie plays before
 * its file exists. Then the file is under public/ and keeps the asset contract.
 */
function modelFileIssues(entry: Model, files: ModelFiles): AssetIssue[] {
  const { file, height, placeholder } = entry.model3d;
  const field = `models[id=${entry.id}].model3d.file`;
  const problem = modelFileProblem({ id: entry.id, kind: entry.kind, file, placeholder });
  if (problem) return [{ file: MODELS_FILE, field, message: problem }];
  const bytes = Object.hasOwn(files, file) ? files[file] : undefined;
  if (!bytes) return [{ file: MODELS_FILE, field, message: `"${file}" is not under public/` }];
  return checkModel(bytes, entry.kind, `public/${file}`, height).map(({ file, rule, message }) => ({
    file,
    field: rule,
    message,
  }));
}

/** A model's glb file, if it is under public/ and reads as glb; checkModel reports it otherwise. */
function glbFile(file: string, files: ModelFiles): Glb | null {
  const bytes = Object.hasOwn(files, file) ? files[file] : undefined;
  if (!bytes) return null;
  try {
    return readGlb(bytes);
  } catch {
    return null;
  }
}

/** The `state_<name>` variants of an object's glb file, cached by object id. */
function statesForObject(
  objectId: string,
  content: Content,
  registry: Registry,
  files: ModelFiles,
  cache: Map<string, { states: Set<string>; file: string } | null>,
): { states: Set<string>; file: string } | null {
  if (cache.has(objectId)) return cache.get(objectId) ?? null;
  const prop = Object.hasOwn(content.objects, objectId) ? content.objects[objectId] : undefined;
  const entry = prop && Object.hasOwn(registry, prop.model) ? registry[prop.model] : undefined;
  if (!entry || entry.kind !== 'object') {
    cache.set(objectId, null);
    return null;
  }
  const glb = glbFile(entry.model3d.file, files);
  if (!glb) {
    cache.set(objectId, null);
    return null;
  }
  const states = new Set<string>();
  for (const node of glb.nodes) {
    if (node.name.startsWith('state_') && node.name.length > 'state_'.length) {
      states.add(node.name.slice('state_'.length));
    }
  }
  const info = { states, file: `public/${entry.model3d.file}` };
  cache.set(objectId, info);
  return info;
}

/** The room `id`'s hit nodes, seats, places, prop states and floor points in its scene's glb, `file`. */
function sceneIssues(
  id: string,
  room: Room,
  content: Content,
  glb: Glb,
  file: string,
  registry: Registry,
  files: ModelFiles,
  objectStates: Map<string, { states: Set<string>; file: string } | null>,
): AssetIssue[] {
  const issues: AssetIssue[] = [];
  const nodes = new Set(glb.nodes.map((node) => node.name));
  for (const hotspot of room.hotspots) {
    if (!('node' in hotspot.target)) continue;
    const node = `hit_${hotspot.target.node}`;
    if (!nodes.has(node)) {
      const message = `has no node "${node}" for the hotspot "${hotspot.id}" of content/rooms/${id}.json`;
      issues.push({ file, field: `nodes: ${node}`, message });
    }
  }
  // Doors (schema 1.40): the leaf that swings open, and the point behind it.
  for (const hotspot of room.hotspots) {
    if (!hotspot.door || !('node' in hotspot.target)) continue;
    for (const part of [`leaf_${hotspot.target.node}`, `spawn_${hotspot.target.node}`]) {
      if (nodes.has(part)) continue;
      const message = `has no node "${part}" for the door "${hotspot.id}" of content/rooms/${id}.json`;
      issues.push({ file, field: `nodes: ${part}`, message });
    }
  }
  // Seats (schema 1.39): a placement's, a stop's, and those its interactions and cutscenes sit on.
  for (const { seat, field } of seatsOf(room)) {
    if (nodes.has(`seat_${seat}`)) continue;
    issues.push({ file: `content/rooms/${id}.json`, field, message: `"${seat}" is not a seat of ${file}: it has no node "seat_${seat}"` });
  }
  // The seat slept on each night (schema 1.96, weeks.day.sleep.lie).
  const sleep = content.weeks?.day?.sleep;
  if (sleep?.room === id && sleep.lie !== undefined && !nodes.has(`seat_${sleep.lie}`)) {
    issues.push({ file: 'content/weeks.json', field: 'day.sleep.lie', message: `"${sleep.lie}" is not a seat of ${file}: it has no node "seat_${sleep.lie}"` });
  }
  // Shots (schema 1.77): every scene camera a `pullBack` pulls back to.
  for (const { shot, field } of shotsOf(room)) {
    if (nodes.has(`cam_${shot}`)) continue;
    issues.push({ file: `content/rooms/${id}.json`, field, message: `"${shot}" is not a camera of ${file}: it has no node "cam_${shot}"` });
  }
  // Places and prop states (schema 1.45, #581): every place must exist as `place_<id>`, and every
  // state must exist as `state_<name>` on the object's model.
  const { places, objectStateRefs, placeStateRefs } = propsOf(room);
  const fills = placeFills(room);
  for (const { place, field } of places) {
    if (nodes.has(`place_${place}`)) continue;
    issues.push({
      file: `content/rooms/${id}.json`,
      field,
      message: `"${place}" is not a place of ${file}: it has no node "place_${place}"`,
    });
  }
  for (const { object, state, field } of objectStateRefs) {
    const info = statesForObject(object, content, registry, files, objectStates);
    if (info && !info.states.has(state)) {
      issues.push({
        file: `content/rooms/${id}.json`,
        field,
        message: `"${state}" is not a state of ${info.file}: it has no node "state_${state}"`,
      });
    }
  }
  for (const { place, state, field } of placeStateRefs) {
    if (!nodes.has(`place_${place}`)) continue;
    const objects = fills.get(place);
    if (!objects) {
      issues.push({ file: `content/rooms/${id}.json`, field, message: `nothing is ever put on "${place}" in this room, so it does nothing` });
      continue;
    }
    for (const object of objects) {
      const info = statesForObject(object, content, registry, files, objectStates);
      if (info && !info.states.has(state)) {
        issues.push({
          file: `content/rooms/${id}.json`,
          field,
          message: `"${state}" is not a state of ${info.file}: it has no node "state_${state}"`,
        });
      }
    }
  }
  const metres = room.units === 'metres';
  const message = metres
    ? `is not on the "floor" of ${file}, straight down at it`
    : `does not land on the "floor" of ${file}, seen from its "cam_main"`;
  for (const point of offFloor(glb, floorPoints(id, room, content), room.units)) {
    const at = metres ? `{x: ${point.x}, z: ${point.y}}` : `(${point.x}, ${point.y})`;
    issues.push({ file: point.file, field: point.field, message: `${at} ${message}` });
  }
  return issues;
}

/** Every place and prop state reference in a room (schema 1.45, #581). */
function propsOf(room: Room) {
  const places: { place: string; field: string }[] = [];
  const objectStateRefs: { object: string; state: string; field: string }[] = [];
  const placeStateRefs: { place: string; state: string; field: string }[] = [];
  const checkEffects = (list: readonly Effect[], at: string) =>
    eachEffect(list, at, (effect, field) => {
      if ('propState' in effect) {
        places.push({ place: effect.at, field: `${field}.at` });
        placeStateRefs.push({ place: effect.at, state: effect.propState, field: `${field}.propState` });
      }
      if ('hold' in effect && effect.state !== undefined) {
        objectStateRefs.push({ object: effect.hold, state: effect.state, field: `${field}.state` });
      }
    });
  room.props?.forEach((prop, i) => {
    places.push({ place: prop.at, field: `props[${i}].at` });
    if (prop.state !== undefined) objectStateRefs.push({ object: prop.object, state: prop.state, field: `props[${i}].state` });
    if (prop.becomes !== undefined) objectStateRefs.push({ object: prop.object, state: prop.becomes, field: `props[${i}].becomes` });
  });
  for (const hotspot of room.hotspots) {
    const at = `hotspots[id=${hotspot.id}]`;
    if ('entity' in hotspot.target) {
      if (hotspot.target.patrol !== undefined) {
        let heldObject: string | undefined;
        hotspot.target.patrol.path.forEach((entry, i) => {
          if (isPatrolPool(entry) && entry.heldStates && heldObject !== undefined) {
            entry.heldStates.forEach((s, si) => {
              objectStateRefs.push({
                object: heldObject!,
                state: s,
                field: `${at}.target.patrol.path[${i}].heldStates[${si}]`,
              });
            });
          }
          const checkStop = (stop: PatrolStop, path: string, insidePool: boolean) => {
            if (stop.putDown !== undefined) {
              places.push({ place: stop.putDown.at, field: `${path}.putDown.at` });
              if (stop.putDown.state !== undefined) {
                objectStateRefs.push({ object: stop.putDown.object, state: stop.putDown.state, field: `${path}.putDown.state` });
              }
              if (stop.putDown.becomes !== undefined) {
                objectStateRefs.push({ object: stop.putDown.object, state: stop.putDown.becomes, field: `${path}.putDown.becomes` });
              }
              if (!insidePool) heldObject = undefined;
            }
            if (stop.pickUp !== undefined) places.push({ place: stop.pickUp, field: `${path}.pickUp` });
            if (stop.propState !== undefined) {
              places.push({ place: stop.propState.at, field: `${path}.propState.at` });
              placeStateRefs.push({ place: stop.propState.at, state: stop.propState.state, field: `${path}.propState.state` });
            }
            const held = heldOf(stop);
            if (held !== undefined) {
              if (!insidePool) heldObject = held.object;
              if (held.state !== undefined) {
                const stateField =
                  typeof stop.hold === 'object' && stop.hold.state !== undefined ? `${path}.hold.state` : `${path}.state`;
                objectStateRefs.push({ object: held.object, state: held.state, field: stateField });
              }
            } else if (stop.putAway && !insidePool) {
              heldObject = undefined;
            }
            if (stop.heldState !== undefined && stop.heldState !== 'next' && heldObject !== undefined) {
              objectStateRefs.push({ object: heldObject, state: stop.heldState, field: `${path}.heldState` });
            }
            // Table service customer stop place (schema 1.59, #582): explicit `place`, or `seat` -> `place_<seat>` when ordering.
            if (stop.place !== undefined) {
              places.push({ place: stop.place, field: `${path}.place` });
            } else if (stop.orders !== undefined) {
              const mapped = seatPlace(stop.seat, stop.place);
              if (mapped !== undefined) places.push({ place: mapped, field: `${path}.seat` });
            }
          };
          if (isPatrolPool(entry)) {
            entry.from.forEach((pt, j) => {
              const stop = 'at' in pt ? pt : { at: pt };
              checkStop(stop, `${at}.target.patrol.path[${i}].from[${j}]`, true);
            });
          } else {
            const stop = 'at' in entry ? entry : { at: entry };
            checkStop(stop, `${at}.target.patrol.path[${i}]`, false);
          }
        });
      }
      // An object's state (schema 1.71).
      if (hotspot.target.state !== undefined) {
        objectStateRefs.push({ object: hotspot.target.entity, state: hotspot.target.state, field: `${at}.target.state` });
      }
      // Table service placement place (schema 1.59, #582): explicit `place`, or `seat` -> `place_<seat>` when ordering.
      // On an object (schema 1.71), the place it stands on.
      if (hotspot.target.place !== undefined) {
        places.push({ place: hotspot.target.place, field: `${at}.target.place` });
      } else if (hotspot.target.orders !== undefined) {
        const mapped = seatPlace(hotspot.target.seat, hotspot.target.place);
        if (mapped !== undefined) places.push({ place: mapped, field: `${at}.target.seat` });
      }
      // Table service server `serves` places (schema 1.59, #582).
      const serves = hotspot.target.serves;
      if (serves !== undefined) {
        const fromPlace = servicePointPlace(serves.from);
        if (fromPlace !== undefined) {
          places.push({
            place: fromPlace,
            field: typeof serves.from === 'string' ? `${at}.target.serves.from` : `${at}.target.serves.from.place`,
          });
        }
        serves.tables.forEach((entry, i) => {
          const tablePlace = serviceTablePlace(entry);
          places.push({
            place: tablePlace,
            field: typeof entry === 'string' ? `${at}.target.serves.tables[${i}]` : `${at}.target.serves.tables[${i}].place`,
          });
        });
        if (serves.back !== undefined) {
          const backPlace = servicePointPlace(serves.back);
          if (backPlace !== undefined) {
            places.push({
              place: backPlace,
              field: typeof serves.back === 'string' ? `${at}.target.serves.back` : `${at}.target.serves.back.place`,
            });
          }
        }
      }
    }
    hotspot.interactions.forEach((interaction, i) => checkEffects(interaction.effects, `${at}.interactions[${i}].effects`));
  }
  room.onStart?.forEach((reaction, i) => checkEffects(reaction.effects, `onStart[${i}].effects`));
  return { places, objectStateRefs, placeStateRefs };
}

/**
 * The states, places and seats that effects outside the room files name (schema 1.56, #598, #590).
 * Which room such an effect plays in isn't known, so a seat or a `propState` is a problem only when
 * it could work in no room at all.
 */
function nonRoomIssues(
  content: Content,
  scenes: readonly RoomScene[] | null,
  registry: Registry,
  files: ModelFiles,
  objectStates: Map<string, { states: Set<string>; file: string } | null>,
): AssetIssue[] {
  const issues: AssetIssue[] = [];
  /** Whether the object's model has the state, or can't say, which is reported as the model's problem. */
  const hasState = (object: string, state: string) =>
    statesForObject(object, content, registry, files, objectStates)?.states.has(state) ?? true;
  eachNonRoomEffect(content, (effect, file, field) => {
    if ('hold' in effect && effect.state !== undefined) {
      const info = statesForObject(effect.hold, content, registry, files, objectStates);
      if (info && !info.states.has(effect.state)) {
        issues.push({
          file,
          field: `${field}.state`,
          message: `"${effect.state}" is not a state of ${info.file}: it has no node "state_${effect.state}"`,
        });
      }
    }
    if (!scenes) return;
    const seat = 'sit' in effect ? { id: effect.sit, key: 'sit' } : 'lie' in effect ? { id: effect.lie, key: 'lie' } : null;
    if (seat && !scenes.some(({ nodes }) => nodes.has(`seat_${seat.id}`))) {
      issues.push({ file, field: `${field}.${seat.key}`, message: `"${seat.id}" is not a seat of any room: no scene has a node "seat_${seat.id}"` });
    }
    if ('propState' in effect) {
      const { at, propState: state } = effect;
      const withPlace = scenes.filter(({ nodes }) => nodes.has(`place_${at}`));
      const filled = withPlace.flatMap(({ fills }) => fills.get(at) ?? []);
      if (withPlace.length === 0) {
        issues.push({ file, field: `${field}.at`, message: `"${at}" is not a place of any room: no scene has a node "place_${at}"` });
      } else if (filled.length === 0) {
        issues.push({ file, field: `${field}.propState`, message: `nothing is ever put on "${at}" in any room, so it does nothing` });
      } else if (!filled.some((objects) => [...objects].every((object) => hasState(object, state)))) {
        const lacking = [...new Set(filled.flatMap((objects) => [...objects]))].filter((object) => !hasState(object, state));
        issues.push({
          file,
          field: `${field}.propState`,
          message: `"${state}" is not a state of what stands on "${at}": ${lacking.map((o) => `"${o}"`).join(', ')} has no node "state_${state}"`,
        });
      }
    }
  });
  return issues;
}

/** Every seat the room's content names, by its field: placements', stops' and `sit` effects' in its hotspots and cutscenes. */
function seatsOf(room: Room): { seat: string; field: string }[] {
  const seats: { seat: string; field: string }[] = [];
  const effects = (list: readonly Effect[], at: string) =>
    eachEffect(list, at, (effect, field) => {
      if ('sit' in effect) seats.push({ seat: effect.sit, field: `${field}.sit` });
      if ('lie' in effect) seats.push({ seat: effect.lie, field: `${field}.lie` });
    });
  room.seatGroups?.forEach((group, g) => {
    group.forEach((seat, i) => seats.push({ seat, field: `seatGroups[${g}][${i}]` }));
  });
  for (const hotspot of room.hotspots) {
    const at = `hotspots[id=${hotspot.id}]`;
    if ('entity' in hotspot.target) {
      if (hotspot.target.seat !== undefined) seats.push({ seat: hotspot.target.seat, field: `${at}.target.seat` });
      hotspot.target.seats?.forEach((seat, i) => seats.push({ seat, field: `${at}.target.seats[${i}]` }));
      if (hotspot.target.patrol !== undefined) {
        eachPatrolStop(hotspot.target.patrol, (stop, field) => {
          if (stop.seat !== undefined) seats.push({ seat: stop.seat, field: `${at}.target.patrol.${field}.seat` });
          stop.seats?.forEach((seat, si) => seats.push({ seat, field: `${at}.target.patrol.${field}.seats[${si}]` }));
        });
      }
    }
    hotspot.interactions.forEach((interaction, i) => effects(interaction.effects, `${at}.interactions[${i}].effects`));
  }
  room.onStart?.forEach((reaction, i) => effects(reaction.effects, `onStart[${i}].effects`));
  return seats;
}

/** Every scene camera the room's `pullBack` effects name, by its field: its hotspots' and its cutscenes'. */
function shotsOf(room: Room): { shot: string; field: string }[] {
  const shots: { shot: string; field: string }[] = [];
  const effects = (list: readonly Effect[], at: string) =>
    eachEffect(list, at, (effect, field) => {
      if ('pullBack' in effect) shots.push({ shot: effect.pullBack, field: `${field}.pullBack` });
    });
  for (const hotspot of room.hotspots) {
    hotspot.interactions.forEach((interaction, i) => effects(interaction.effects, `hotspots[id=${hotspot.id}].interactions[${i}].effects`));
  }
  room.onStart?.forEach((reaction, i) => effects(reaction.effects, `onStart[${i}].effects`));
  return shots;
}

/** Every floor point of the room `id`, by the file and field it is in: the exits into it are in other rooms. */
function floorPoints(id: string, room: Room, content: Content): (FloorPoint & { file: string; field: string })[] {
  const file = `content/rooms/${id}.json`;
  const points = [
    { ...room.start, file, field: 'start' },
    ...room.walkable.map((point, i) => ({ ...point, file, field: `walkable[${i}]` })),
  ];
  for (const hotspot of room.hotspots) {
    points.push({ ...hotspot.walkTo, file, field: `hotspots[id=${hotspot.id}].walkTo` });
    if ('entity' in hotspot.target) {
      points.push({ ...hotspot.target.at, file, field: `hotspots[id=${hotspot.id}].target.at` });
      if (hotspot.target.patrol !== undefined) {
        eachPatrolStop(hotspot.target.patrol, (stop, field, bare) => {
          const path = `hotspots[id=${hotspot.id}].target.patrol.${field}`;
          points.push({ ...stop.at, file, field: `${path}${bare ? '' : '.at'}` });
          // Where a stop faces (schema 1.38), as a placement's `faces`: anywhere on the 3D floor.
          if (stop.faces !== undefined && stop.faces !== 'camera') points.push({ ...stop.faces, file, field: `${path}.faces` });
        });
      }
      const { faces } = hotspot.target;
      if (faces !== undefined && faces !== 'camera') {
        points.push({ ...faces, file, field: `hotspots[id=${hotspot.id}].target.faces` });
      }
      if (hotspot.target.visit?.from) {
        points.push({ ...hotspot.target.visit.from, file, field: `hotspots[id=${hotspot.id}].target.visit.from` });
      }
      const serves = hotspot.target.serves;
      if (serves !== undefined) {
        const base = `hotspots[id=${hotspot.id}].target.serves`;
        const fromAt = servicePointAt(serves.from);
        if (fromAt) points.push({ ...fromAt, file, field: `${base}.from.at` });
        const fromFaces = servicePointFaces(serves.from);
        if (fromFaces !== undefined && fromFaces !== 'camera') points.push({ ...fromFaces, file, field: `${base}.from.faces` });
        serves.tables.forEach((entry, i) => {
          const tableAt = serviceTableAt(entry);
          if (tableAt) points.push({ ...tableAt, file, field: `${base}.tables[${i}].at` });
          const tableFaces = serviceTableFaces(entry);
          if (tableFaces !== undefined && tableFaces !== 'camera') points.push({ ...tableFaces, file, field: `${base}.tables[${i}].faces` });
        });
        if (serves.back !== undefined) {
          const backAt = servicePointAt(serves.back);
          if (backAt) points.push({ ...backAt, file, field: `${base}.back.at` });
          const backFaces = servicePointFaces(serves.back);
          if (backFaces !== undefined && backFaces !== 'camera') points.push({ ...backFaces, file, field: `${base}.back.faces` });
        }
      }
    }
  }
  for (const [from, other] of Object.entries(content.rooms)) {
    for (const hotspot of other.hotspots) {
      hotspot.interactions.forEach((interaction, i) =>
        interaction.effects.forEach((effect, j) => {
          if (!('goTo' in effect) || effect.goTo !== id || !effect.at) return;
          const field = `hotspots[id=${hotspot.id}].interactions[${i}].effects[${j}].at`;
          points.push({ ...effect.at, file: `content/rooms/${from}.json`, field });
        }),
      );
    }
  }
  // A game started in an act begins here (schema 1.34).
  for (const act of content.acts) {
    if (act.start?.room === id && act.start.at) points.push({ ...act.start.at, file: 'content/acts.json', field: `acts[id=${act.id}].start.at` });
  }
  return points;
}
