import { allHold, type Hotspot, hotspotName, type Room, withBandName, withWhereabouts } from '../../domain';
import type { Session } from '../session';

export interface UiBar {
  readonly element: HTMLElement;
  /** Shows a room's label and hint, with nothing hovered. */
  show(room: Room): void;
  /** The hotspot under the pointer or focus changed. */
  hover(h: Hotspot | null): void;
  /** The feed's `[BAND NAME]` banner is under the pointer or focus. */
  hoverBandName(): void;
  /** An inventory item is under the pointer or focus; null when none is. */
  hoverItem(id: string | null): void;
}

/**
 * The UI bar under the scene (STYLE.md, UI bar): the location label, the action line (the
 * verb muted, the name in sign gold) and the hint, again for what is hovered when the session's
 * selection changes. The inventory and world switcher sit on it.
 */
export function createUiBar(doc: Document, session: Session, mirror: { hover(name: string): void }): UiBar {
  const bar = doc.createElement('div');
  bar.className = 'ui-bar';
  const label = doc.createElement('p');
  label.className = 'ui-bar-label';
  const action = doc.createElement('p');
  action.className = 'ui-bar-action';
  const verb = doc.createElement('span');
  verb.className = 'ui-bar-verb';
  const name = doc.createElement('span');
  name.className = 'ui-bar-name';
  action.append(verb, name);
  const hint = doc.createElement('p');
  hint.className = 'ui-bar-hint';
  bar.append(label, action, hint);

  let room: Room | null = null;
  let hovered: Hotspot | null = null;
  let onBanner = false;
  const sub = (text: string) => withBandName(text, session.state.bandName);
  const roomHint = (r: Room) => {
    const matched = r.hints?.find((entry) => allHold(session.content, session.state, entry.when));
    return withWhereabouts(session.content, session.state, sub(matched?.text ?? r.hint));
  };
  const setActionLine = (v: string, n: string) => {
    verb.textContent = sub(v);
    name.textContent = sub(n);
  };
  const itemName = (id: string) => session.content.items[id]?.name ?? id;
  const hoverBandName = () => {
    hovered = null;
    onBanner = true;
    const current = session.state.bandName;
    const banner = withBandName('{band}', current);
    mirror.hover(banner);
    setActionLine(current ? 'Rename' : 'Name', banner);
  };
  const hover = (h: Hotspot | null) => {
    hovered = h;
    onBanner = false;
    // A stranger is called by its description until the player hears its name (domain/names.ts).
    const called = h ? hotspotName(session.content, session.state, h) : '';
    mirror.hover(h ? sub(called) : '');
    const { selected } = session.state;
    if (selected !== null) {
      const item = itemName(selected);
      setActionLine(h ? `Use ${item} on` : 'Use', h ? called : item);
    } else if (room) {
      setActionLine(h ? h.verb : room.place.verb, h ? called : room.place.name);
    }
  };
  session.subscribe((event) => {
    if (event.type === 'selected' || (event.type === 'named' && !onBanner)) hover(hovered);
    else if (event.type === 'bandNamed' && room) {
      label.textContent = sub(room.label);
      hint.textContent = roomHint(room);
      if (onBanner) hoverBandName();
      else hover(hovered);
    } else if (room?.hints) {
      hint.textContent = roomHint(room);
    }
  });
  return {
    element: bar,
    show(next) {
      room = next;
      label.textContent = sub(next.label);
      hint.textContent = roomHint(next);
      hovered = null;
      onBanner = false;
      setActionLine(next.place.verb, next.place.name);
    },
    hover,
    hoverBandName,
    hoverItem(id) {
      if (id === null) hover(null);
      else {
        onBanner = false;
        setActionLine('Use', itemName(id));
      }
    },
  };
}
