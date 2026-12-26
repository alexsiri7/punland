import { type FloorPoint, weekActionsLeft } from '../domain';
import type { AnimationName } from '../presentation/renderer';
import { createLineQueue } from '../presentation/ui/speech';
import type { GameSession } from './session';

/**
 * What the canvas shows, mirrored on #game for tests and the DOM (tests/e2e/play.ts):
 * data-scene (room id), data-world (its world), data-player ("x,y": the floor point, in whole scene
 * pixels, or in a room in metres "x,z" to the centimetre),
 * data-hover (the hotspot under the pointer), data-say (the line being said, by anyone, each
 * in turn as the speech line shows them; empty when silent), data-act (the act being played),
 * data-player-animation (the clip the player plays), data-player-yaw (the way the player faces as
 * drawn, in degrees, 0 to the camera) and data-player-stride (the ground speed in m/s the player's
 * walk or run clip steps at as drawn, 0 standing: #492, #493), data-clips (the clip each
 * character and the player play as drawn, "who:clip" joined by spaces, who a hotspot or "player",
 * the clip "base+upper" when the upper body plays another, as a `perform` or `gesture` does) and
 * data-notes ("on" while musical notes rise from a performer, else "off"), data-doors (the door
 * hotspots whose leaf is open now, at all, joined by spaces; schema 1.40), and data-cue (on while a cutscene holds the
 * player's input, off otherwise; first written once the room's cutscene, if any, has begun), and
 * data-moved (each placed entity a `move` sent somewhere, "hotspot:x,y" joined by spaces, where it
 * is going), data-goals (the current act's reached goals, by id, joined by spaces: the panel
 * lets a reached goal fade, so tests read it here) and data-song (a song being written: "picking"
 * its candidates, "composing" once they are in, "sung" once it is composed, otherwise left out),
 * and data-filter (the current act's `filter`, which style.css lays over the view; left out for none). The player, speech and the act follow
 * the session's events, and the clip follows the app's animator (app/animation.ts) and the cue the app's frames. The room follows the
 * view, which says when it has drawn it and takes clicks there, and hover follows the UI
 * (presentation/ui), which reports it: it is the pointer's and not the session's.
 */
/** What only the view and the UI know, for the mirror. */
export interface ViewMirror {
  /** The session's room is drawn and takes input. */
  shown(): void;
  /** The name of the hotspot under the pointer, empty for none. */
  hover(name: string): void;
  /** The clip the player plays now. */
  playerAnimation(clip: AnimationName): void;
  /** Whether a cutscene's wait holds the player's input now. */
  cue(on: boolean): void;
  /** Whether a line is up now, as data-say shows it. */
  saying(): boolean;
  /** How the player moves as drawn (Renderer.motion): data-player-yaw (degrees) and data-player-stride (m/s). */
  motion(motion: { yaw: number; stride: number } | null): void;
  /** What is drawn (Renderer.drawn): data-clips, data-notes, data-doors and data-props. */
  drawn(drawn: { clips: Record<string, string>; notes: number; doors?: string[]; props?: Record<string, string> } | null): void;
}

export function createMirror(container: HTMLElement, session: GameSession): ViewMirror {
  const data = container.dataset;
  data.playerAnimation = 'idle';
  const lines = createLineQueue((line) => {
    data.say = line?.text ?? '';
  }, session);
  /** A floor point of the current room as the mirror writes it: whole pixels, or metres to the centimetre. */
  const written = (at: FloorPoint) => {
    const metres = session.content.rooms[session.state.room]?.units === 'metres';
    const round = (n: number) => (metres ? String(Math.round(n * 100) / 100) : String(Math.round(n)));
    return `${round(at.x)},${round(at.y)}`;
  };
  const place = (at: FloorPoint) => {
    data.player = written(at);
  };
  session.subscribe((event) => {
    if (event.type === 'moved') place(event.at);
    else if (event.type === 'said') lines.say(event.line, event.by, event.thought, event.stays);
    else if (event.type === 'hushed') lines.hush();
    else if (event.type === 'skipped') lines.skip();
    else if (event.type === 'actStarted') {
      data.act = event.act;
      filter();
    }
    if (event.type === 'goalReached' || event.type === 'actStarted') data.goals = session.state.goals.join(' ');
    else if (event.type === 'entityMoved') moved();
    if (event.type === 'entityMoved' || event.type === 'songPicked' || event.type === 'songRequested') song();
    else if (event.type === 'songComposed') {
      data.song = 'sung';
      data.songs = String(session.state.songsWritten);
    } else if (event.type === 'bandNamed') {
      data.bandName = event.name;
    }
    if (
      event.type === 'saved' ||
      event.type === 'actStarted' ||
      event.type === 'dayStarted' ||
      event.type === 'dayEnded' ||
      event.type === 'eveStarted' ||
      event.type === 'weekShowDue' ||
      event.type === 'weekDirectorRequested' ||
      event.type === 'weekClosed' ||
      event.type === 'weekResultsDismissed'
    ) {
      weeks();
    }
  });
  const weeks = () => {
    const { week, day, weekClosing } = session.state;
    if (week !== undefined && week > 0) data.week = String(week);
    else delete data.week;
    if (day !== undefined && day > 0) data.day = String(day);
    else delete data.day;
    const left = weekActionsLeft(session.content, session.state);
    if (left !== undefined) data.weekActionsLeft = String(left);
    else delete data.weekActionsLeft;
    if (weekClosing) data.weekResults = weekClosing.status;
    else delete data.weekResults;
  };
  const filter = () => {
    const look = session.content.acts.find((act) => act.id === session.state.act)?.filter;
    if (look) data.filter = look;
    else delete data.filter;
  };
  const song = () => {
    const { composing } = session.state;
    if (composing) data.song = composing.asked ? 'composing' : 'picking';
    else if (data.song !== 'sung') delete data.song;
  };
  const moved = () => {
    const prefix = `${session.state.room}/`;
    data.moved = Object.entries(session.state.placed)
      .filter(([key]) => key.startsWith(prefix))
      .map(([key, at]) => `${key.slice(prefix.length)}:${written(at)}`)
      .join(' ');
  };
  return {
    shown() {
      const { room, at } = session.state;
      data.scene = room;
      data.world = session.content.rooms[room]?.world ?? '';
      data.hover = '';
      data.act = session.state.act;
      filter();
      data.goals = session.state.goals.join(' ');
      place(at);
      moved();
      song();
      weeks();
      if (session.state.bandName !== undefined) data.bandName = session.state.bandName;
      else delete data.bandName;
      if (session.state.songsWritten > 0) data.songs = String(session.state.songsWritten);
      else delete data.songs;
      lines.hush();
    },
    hover(name) {
      data.hover = name;
    },
    playerAnimation(clip) {
      data.playerAnimation = clip;
    },
    cue(on) {
      const cue = on ? 'on' : 'off';
      if (data.cue !== cue) data.cue = cue;
    },
    saying() {
      return (data.say ?? '') !== '';
    },
    motion(motion) {
      if (!motion) return;
      const degrees = Math.round((motion.yaw * 180) / Math.PI);
      const yaw = String(((((degrees + 180) % 360) + 360) % 360) - 180);
      const stride = motion.stride.toFixed(2);
      if (data.playerYaw !== yaw) data.playerYaw = yaw;
      if (data.playerStride !== stride) data.playerStride = stride;
    },
    drawn(drawn) {
      if (!drawn) return;
      const clips = Object.entries(drawn.clips)
        .map(([who, clip]) => `${who}:${clip}`)
        .sort()
        .join(' ');
      const notes = drawn.notes > 0 ? 'on' : 'off';
      if (data.clips !== clips) data.clips = clips;
      if (data.notes !== notes) data.notes = notes;
      const doors = [...(drawn.doors ?? [])].sort().join(' ');
      if (data.doors !== doors) data.doors = doors;
      const props = Object.entries(drawn.props ?? {})
        .map(([place, prop]) => `${place}:${prop}`)
        .sort()
        .join(' ');
      if (data.props !== props) data.props = props;
    },
  };
}
