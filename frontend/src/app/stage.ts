import { type Content, type FloorPoint, type GameEvent, type GameState, type Hotspot, placedAt, type Room, type StageClip, stageClip } from '../domain';
import type { AnimationName, Renderer } from '../presentation/renderer';
import type { GameSession } from './session';

/**
 * Whether the character of `hotspot` waits for a show before it plays: placed in the pose `play` in
 * the real world. Online (the band's page, the photo booth) the band holds its playing pose always.
 */
export function waitsForShow(room: Pick<Room, 'world'>, hotspot: Pick<Hotspot, 'target'>): boolean {
  return 'entity' in hotspot.target && hotspot.target.pose === 'play' && room.world !== 'online';
}

/** How long a performer sings to one part of the crowd before turning to the next. */
export const CROWD_LOOK_MS = 2600;
/** Where a performer looks in turn, in radians off straight ahead: one end of the crowd, the middle, the other end, and back. */
const CROWD_SWEEP = [0, -0.6, 0, 0.6];

/** The loop a character on stage plays: its instrument's in the player's band, or in somebody else's show (Bark's band in Act 3) the one it plays first. */
function loopOf(content: Content, state: GameState, character: string, others: boolean): StageClip | undefined {
  if (!others || state.band.some((member) => member.character === character)) return stageClip(content, state.band, character);
  const own = content.characters[character]?.plays?.[0];
  return own && stageClip(content, [{ character, instrument: own.instrument }], character);
}

/**
 * The band on stage (scenes spec, "Playing on stage"): a character placed in the pose `play` plays
 * the stage loop of its instrument in the band only while a show is on in the room, that is while
 * the player holds something (their guitar), once they have walked up to where they play, or performs, or a character in the room performs (the
 * rival's `perform: strum`). Until then, and once it is over, it stands idle: no loop, no notes.
 * The loop is told to the renderer as a performance (Renderer.perform), which the next room drawn
 * forgets, so `shown` starts afresh.
 *
 * On such a stage, a character who performs plays to the whole crowd: `frame` turns them from one
 * end of it to the other and back, or with reduced motion (`still`) keeps them facing its middle.
 * The player, standing by, turns to watch them.
 */
export function stageBand(
  session: Pick<GameSession, 'content' | 'state' | 'isPresent'>,
  renderer: Pick<Renderer, 'perform' | 'turnToward'> & Partial<Pick<Renderer, 'face'>>,
  still: () => boolean = () => false,
) {
  let holding = false;
  /** The player has taken up what they hold but is still on their way: the band waits for them. */
  let coming = false;
  let singing = false;
  /** Characters performing by a `perform` effect, by hotspot. */
  const performing = new Set<string>();
  /** The loop each band member plays now, by hotspot. */
  const playing = new Map<string, AnimationName>();

  /** How far into its sweep of the crowd each of them on a stage is, in ms, and the part it looks at now. */
  const sweeps = new Map<string, { ms: number; part: number | null }>();

  /** The character of `hotspot` starts to perform: on a band's stage, to the crowd, and the player watches. */
  const takeStage = (hotspot: string) => {
    const { content, state } = session;
    const room = content.rooms[state.room];
    const placed = room?.hotspots.find((h) => h.id === hotspot);
    if (!room || room.units !== 'metres' || !placed || !('entity' in placed.target)) return;
    if (!room.hotspots.some((h) => waitsForShow(room, h))) return;
    if (!sweeps.has(hotspot)) sweeps.set(hotspot, { ms: 0, part: null });
    if (!state.hidden && state.walk === null) renderer.face?.('player', hotspot);
  };

  /** Whether the player walks, or the cutscene walks them next (a beat before it, or between two goes). */
  const walkingUp = () => {
    const { walk, cue } = session.state;
    const next = cue?.effects.find((effect) => !('wait' in effect));
    return walk !== null || (next !== undefined && 'move' in next && next.move === 'player');
  };

  const sync = () => {
    const { content, state } = session;
    const room = content.rooms[state.room];
    if (!room) return;
    const live = (holding && !coming) || singing || performing.size > 0;
    const others = !holding && !singing;
    for (const h of room.hotspots) {
      const target = h.target;
      if (!('entity' in target) || !waitsForShow(room, h) || performing.has(h.id)) continue;
      const clip = (live && session.isPresent(h) ? loopOf(content, state, target.entity, others) : undefined) ?? null;
      if (clip === (playing.get(h.id) ?? null)) continue;
      if (clip === null) playing.delete(h.id);
      else playing.set(h.id, clip);
      renderer.perform?.(h.id, clip);
    }
  };

  return {
    /** A session event: what the player holds, who performs, who is in the band and who is present. */
    event(event: GameEvent): void {
      if (event.type === 'roomChanged') {
        holding = false;
        coming = false;
        singing = false;
        performing.clear();
        sweeps.clear();
        playing.clear();
        return;
      }
      if (event.type === 'held' && event.who === 'player') {
        // Taken up again in the middle of a show (another state of it), the band plays on.
        coming = event.model !== null && (coming || !holding);
        holding = event.model !== null;
      }
      else if (event.type === 'performed') {
        if (event.who === 'player') singing = event.perform !== null;
        else if (event.perform === null) {
          performing.delete(event.who);
          sweeps.delete(event.who);
        } else {
          performing.add(event.who);
          playing.delete(event.who);
          takeStage(event.who);
        }
      }
      // Sent somewhere by a cutscene, the renderer stops its loop: told again, it plays on once there.
      else if (event.type === 'entityMoved') {
        performing.delete(event.hotspot);
        sweeps.delete(event.hotspot);
        playing.delete(event.hotspot);
      }
      if (coming && !walkingUp()) coming = false;
      sync();
    },
    /** Whoever performs on the stage looks over the crowd, `dtMs` later. */
    frame(dtMs: number): void {
      const { content, state } = session;
      for (const [id, sweep] of sweeps) {
        const target = content.rooms[state.room]?.hotspots.find((h) => h.id === id)?.target;
        if (!target || !('entity' in target)) continue;
        // Talked to, it is turned to the player; it goes back to the crowd after.
        if (state.talking === target.entity || state.chat === target.entity) {
          sweep.part = null;
          continue;
        }
        sweep.ms += dtMs;
        const part = still() ? 0 : Math.floor(sweep.ms / CROWD_LOOK_MS) % CROWD_SWEEP.length;
        if (part === sweep.part) continue;
        sweep.part = part;
        const at: FloorPoint = placedAt(state, state.room, id, target.at);
        const yaw = CROWD_SWEEP[part]!;
        renderer.turnToward?.(id, { x: at.x + 4 * Math.sin(yaw), y: at.y + 4 * Math.cos(yaw) });
      }
    },
    /** The room is drawn: its band stands idle until a show is on. */
    shown(): void {
      playing.clear();
      sync();
    },
  };
}
