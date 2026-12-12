import { type GameEvent, stageClip } from '../domain';
import type { AnimationName, Renderer } from '../presentation/renderer';
import type { GameSession } from './session';

/**
 * The band on stage (scenes spec, "Playing on stage"): a character placed in the pose `play` plays
 * the stage loop of its instrument in the band only while a show is on in the room, that is while
 * the player holds something (their guitar) or performs, or a character in the room performs (the
 * rival's `perform: strum`). Until then, and once it is over, it stands idle: no loop, no notes.
 * The loop is told to the renderer as a performance (Renderer.perform), which the next room drawn
 * forgets, so `shown` starts afresh.
 */
export function stageBand(session: Pick<GameSession, 'content' | 'state' | 'isPresent'>, renderer: Pick<Renderer, 'perform'>) {
  let holding = false;
  let singing = false;
  /** Characters performing by a `perform` effect, by hotspot. */
  const performing = new Set<string>();
  /** The loop each band member plays now, by hotspot. */
  const playing = new Map<string, AnimationName>();

  const sync = () => {
    const { content, state } = session;
    const room = content.rooms[state.room];
    if (!room) return;
    const live = holding || singing || performing.size > 0;
    for (const h of room.hotspots) {
      const target = h.target;
      if (!('entity' in target) || target.pose !== 'play' || performing.has(h.id)) continue;
      const clip = (live && session.isPresent(h) ? stageClip(content, state.band, target.entity) : undefined) ?? null;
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
        singing = false;
        performing.clear();
        playing.clear();
        return;
      }
      if (event.type === 'held' && event.who === 'player') holding = event.model !== null;
      else if (event.type === 'performed') {
        if (event.who === 'player') singing = event.perform !== null;
        else if (event.perform === null) performing.delete(event.who);
        else {
          performing.add(event.who);
          playing.delete(event.who);
        }
      }
      sync();
    },
    /** The room is drawn: its band stands idle until a show is on. */
    shown(): void {
      playing.clear();
      sync();
    },
  };
}
