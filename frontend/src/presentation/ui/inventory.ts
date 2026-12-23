import { type ModelId, worldMapOf } from '../../domain';
import type { Session } from '../session';

/** Pixel dimension of the cached square 3D item thumbnail, shared by the panel tile and held chip. */
export const THUMBNAIL_SIZE = 128;

export interface InventoryBar {
  /** The bag, the chip of the item held and the panel the bag opens, in one element. */
  readonly element: HTMLElement;
  /** Closes the panel, if it is open. */
  close(): void;
  /** The bag glows for a moment; `item`, when given, is marked new in the panel until it next closes. */
  flash(item?: string): void;
  /** The bag button, for a call-out. */
  readonly bag: HTMLElement;
  /** The Map button, beside the bag while the cat carries the map (null in a game with no map). */
  readonly map: HTMLElement | null;
}

const SVG = 'http://www.w3.org/2000/svg';
/** A satchel with a flap and a strap, and a cross, on a 24 unit grid. */
const BAG = 'M5 9h14l-1 11H6L5 9zM9 9V7a3 3 0 0 1 6 0v2M5 9l2 4h10l2-4';
const CROSS = 'M7 7l10 10M17 7L7 17';
/** A map folded in three, on a 24 unit grid. */
const MAP = 'M3 6.5l6-2.5 6 2.5 6-2.5v13.5l-6 2.5-6-2.5-6 2.5V6.5zM9 4v13.5M15 6.5V20';
/** A smartphone outline with a home dot, shown in place of the Map button when Online. */
const PHONE = 'M7 3h10a1.5 1.5 0 0 1 1.5 1.5v15a1.5 1.5 0 0 1-1.5 1.5H7A1.5 1.5 0 0 1 5.5 19.5v-15A1.5 1.5 0 0 1 7 3zM10.5 18.2h3';
/** A magnifying glass for inspecting an item up close, on a 24 unit grid. */
const LOUPE = 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4.2-4.2';

/**
 * The inventory (inventory spec, "The bag"), as buttons over the canvas so a player with a
 * keyboard or a screen reader can use it too: a bag button on the UI bar with the number of items
 * carried, which opens a panel of them over the scene, each with its name, and closes it again,
 * as do a click or tap outside the panel, its close button and Escape. Clicking or tapping an item
 * uses it on its own (selects it, when the story gives it no use of its own), or unselects it, or
 * uses the selected item on it, and closes the panel. An item with a use of its own (the map opens
 * the Map) is used on its own whatever is held, unless the two items go together, and has a second
 * button under it, "Use on…", that holds it to use on a hotspot or a character (the map handed to
 * the cop) instead (inventory spec, "Items with a use of their own"). The item held (selected)
 * shows as a chip by the bag, with a button that puts it away, while it waits to be used on a
 * hotspot or a character. The item under the pointer or focus goes to `on.hover`, null once none is.
 *
 * The map is in easy reach too (inventory spec, "The map within reach"): while the cat carries it,
 * a Map button beside the bag, and the M key, use it on its own, as picking it in the panel does.
 * The map is the item whose use of its own goes to a room (the Map), the way between places.
 */
export function createInventoryBar(
  doc: Document,
  session: Session,
  on: { hover(id: string | null): void; click?(): void; inspect?(id: string): void },
  thumbnail?: (model: ModelId, size: number) => Promise<string | null>,
): InventoryBar {
  const itemOf = (id: string) => (Object.hasOwn(session.content.items, id) ? session.content.items[id] : undefined);
  const itemName = (id: string) => itemOf(id)?.name ?? id;
  /** The 3D object model for `id`: its explicit `model`, or `object/<id>` by default. */
  const itemModel = (id: string): ModelId => itemOf(id)?.model ?? `object/${id}`;
  /** Resolved 3D thumbnail data URLs (or null when unavailable), reused synchronously across re-renders. */
  const thumbnails = new Map<ModelId, string | null>();
  /** Whether the story gives the item a use of its own, such as the map's. */
  const usable = (id: string) => (itemOf(id)?.onUse?.length ?? 0) > 0;
  /** Whether the item can be used on any room hotspot or combined with another item. */
  const targetable = (id: string) =>
    (itemOf(id)?.uses?.length ?? 0) > 0 ||
    Object.values(session.content.items).some((it) => it.uses?.some((use) => use.item === id)) ||
    Object.values(session.content.rooms).some((room) =>
      room.hotspots.some((h) => h.interactions.some((inter) => inter.verb === 'use' && inter.item === id)),
    );
  /** Whether either item has a use for the other. */
  const together = (a: string, b: string) =>
    !!itemOf(a)?.uses?.some((use) => use.item === b) || !!itemOf(b)?.uses?.some((use) => use.item === a);
  const element = doc.createElement('div');
  element.className = 'inventory';

  const bag = doc.createElement('button');
  bag.type = 'button';
  bag.className = 'inventory-bag';
  bag.setAttribute('aria-controls', 'inventory-panel');
  bag.setAttribute('aria-expanded', 'false');
  const badge = doc.createElement('span');
  badge.className = 'inventory-count';
  badge.setAttribute('aria-hidden', 'true');
  bag.append(icon(doc, BAG), badge);

  const held = doc.createElement('div');
  held.className = 'inventory-held';
  held.hidden = true;
  const heldIcon = doc.createElement('img');
  heldIcon.alt = '';
  const heldName = doc.createElement('span');
  heldName.className = 'inventory-held-name';
  const putAway = doc.createElement('button');
  putAway.type = 'button';
  putAway.className = 'inventory-put-away';
  putAway.append(icon(doc, CROSS));
  putAway.addEventListener('click', () => {
    on.click?.();
    session.dispatch({ type: 'select', item: null });
  });
  held.append(heldIcon, heldName, putAway);

  // A click or tap outside the open panel closes it, and goes no further: it neither walks nor activates.
  const backdrop = doc.createElement('div');
  backdrop.className = 'inventory-backdrop';
  backdrop.hidden = true;
  backdrop.addEventListener('pointerdown', (event) => event.stopPropagation());
  backdrop.addEventListener('click', (event) => {
    event.stopPropagation();
    close();
  });

  const panel = doc.createElement('div');
  panel.className = 'inventory-panel';
  panel.id = 'inventory-panel';
  panel.hidden = true;
  const head = doc.createElement('div');
  head.className = 'inventory-head';
  const title = doc.createElement('h2');
  title.className = 'inventory-title';
  title.textContent = 'Inventory';
  const shut = doc.createElement('button');
  shut.type = 'button';
  shut.className = 'inventory-close';
  shut.setAttribute('aria-label', 'Close inventory');
  shut.append(icon(doc, CROSS));
  shut.addEventListener('click', () => close());
  head.append(title, shut);
  const list = doc.createElement('ul');
  list.className = 'inventory-items';
  list.setAttribute('role', 'list');
  list.setAttribute('aria-label', 'Inventory');
  const empty = doc.createElement('p');
  empty.className = 'inventory-empty';
  empty.textContent = 'Nothing in the bag.';
  panel.append(head, list, empty);

  const hasWorldMap = () => {
    const room = session.content.rooms[session.state.room];
    return room !== undefined && session.content.worlds.some((w) => w.id === room.world && worldMapOf(session.content, w) !== undefined);
  };
  const anyWorldMap = session.content.worlds.some((w) => worldMapOf(session.content, w) !== undefined);
  const mapItem =
    Object.entries(session.content.items).find(([, def]) =>
      (def.onUse ?? []).some((reaction) => reaction.effects.some((effect) => 'goTo' in effect)),
    )?.[0] ?? null;
  const opensRoom = (item: string, room: string) =>
    (session.content.items[item]?.onUse ?? []).some((reaction) => reaction.effects.some((effect) => 'goTo' in effect && effect.goTo === room));
  let map: HTMLButtonElement | null = null;
  let mapIconPath: SVGPathElement | null = null;
  if (mapItem !== null || anyWorldMap) {
    map = doc.createElement('button');
    map.type = 'button';
    map.className = 'inventory-map';
    const svg = icon(doc, MAP);
    mapIconPath = svg.querySelector('path');
    map.append(svg);
    map.setAttribute('aria-keyshortcuts', 'M');
    map.addEventListener('click', () => {
      on.click?.();
      close();
      if (hasWorldMap()) session.dispatch({ type: 'openWorldMap' });
      else if (mapItem !== null) session.dispatch({ type: 'useItem', item: mapItem });
    });
  }

  element.append(held, ...(map ? [map] : []), bag, backdrop, panel);

  // M opens the map, unless a key is for typing, or the bar takes no input (a cutscene, the map shut).
  doc.addEventListener('keydown', (event) => {
    if (!map || map.hidden || event.key.toLowerCase() !== 'm' || event.ctrlKey || event.metaKey || event.altKey) return;
    const target = event.target as HTMLElement | null;
    if (target?.closest('input, textarea, select, [contenteditable="true"]')) return;
    if (element.closest('[inert]') || map.closest('[inert]')) return;
    event.preventDefault();
    map.click();
  });

  const isOpen = () => !panel.hidden;
  const show = (open: boolean) => {
    panel.hidden = !open;
    backdrop.hidden = !open;
    bag.setAttribute('aria-expanded', String(open));
    element.classList.toggle('inventory-open', open);
  };
  /** Items marked new in the panel, until it next closes. */
  const fresh = new Set<string>();
  function close() {
    if (!isOpen()) return;
    const focused = panel.contains(doc.activeElement);
    show(false);
    if (fresh.size > 0) {
      fresh.clear();
      render();
    }
    // Hiding the item under the pointer fires no pointerleave: the action line lets it go here.
    on.hover(null);
    if (focused) bag.focus();
  }
  const open = () => {
    show(true);
    (list.querySelector('button') ?? shut).focus();
  };
  bag.addEventListener('click', () => {
    on.click?.();
    if (isOpen()) close();
    else open();
  });
  doc.addEventListener(
    'keydown',
    (event) => {
      if (!isOpen() || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      close();
    },
    true,
  );

  /** Whether `id` can combine with another item currently in the bag. */
  const canCombineInBag = (id: string) =>
    session.state.inventory.carried.some((other) => other !== id && together(id, other));

  const select = (id: string) => {
    on.click?.();
    const { selected } = session.state;
    // The held item on this one; else this one on its own (the rules select it, or put it away if
    // it was the one held, when it has no use of its own that holds).
    if (selected !== null && selected !== id && (!usable(id) || together(selected, id))) {
      session.dispatch({ type: 'combine', item: selected, on: id });
      close();
      return;
    }
    session.dispatch({ type: 'useItem', item: id });
    // Stay open when picking an item that can combine with another carried item (e.g. ingredients -> mixing bowl).
    if (session.state.selected === id && canCombineInBag(id)) return;
    close();
  };
  /** Holds the item, to use on a hotspot, a character, or another item in the bag. */
  const hold = (id: string) => {
    on.click?.();
    session.dispatch({ type: 'select', item: id });
    if (canCombineInBag(id)) return;
    close();
  };
  /** Starts with the SVG icon and upgrades to the cached 3D thumbnail when available; an instant photo shows its picture. */
  const applyPicture = (img: HTMLImageElement, id: string, signal: AbortSignal) => {
    // An instant photo (schema 1.98) shows its picture, as a little print.
    const photo = itemOf(id)?.photo;
    img.classList.toggle('inventory-thumb-photo', photo !== undefined);
    if (photo !== undefined) {
      img.classList.remove('inventory-thumb-3d');
      img.src = `/${photo}`;
      return;
    }
    const model = itemModel(id);
    if (thumbnails.has(model)) {
      const cached = thumbnails.get(model);
      if (cached) {
        img.src = cached;
        img.classList.add('inventory-thumb-3d');
      } else {
        img.src = `items/${id}.svg`;
        img.classList.remove('inventory-thumb-3d');
      }
      return;
    }
    img.src = `items/${id}.svg`;
    img.classList.remove('inventory-thumb-3d');
    if (!thumbnail) return;
    void thumbnail(model, THUMBNAIL_SIZE).then(
      (url) => {
        thumbnails.set(model, url);
        if (signal.aborted || !url) return;
        img.src = url;
        img.classList.add('inventory-thumb-3d');
      },
      () => {},
    );
  };
  // Removing a focused or hovered button fires blur/pointerleave: stop listening first.
  let listening = new AbortController();
  const render = () => {
    listening.abort();
    listening = new AbortController();
    const { signal } = listening;
    const { selected } = session.state;
    const { carried } = session.state.inventory;
    list.replaceChildren(
      ...carried.map((id) => {
        const button = doc.createElement('button');
        button.type = 'button';
        button.setAttribute('aria-label', itemName(id));
        button.setAttribute('aria-pressed', String(id === selected));
        if (fresh.has(id)) button.classList.add('inventory-fresh');
        const picture = doc.createElement('img');
        picture.alt = '';
        applyPicture(picture, id, signal);
        const name = doc.createElement('span');
        name.className = 'inventory-name';
        name.setAttribute('aria-hidden', 'true');
        name.textContent = itemName(id);
        button.append(picture, name);
        button.addEventListener('pointerenter', () => on.hover(id), { signal });
        button.addEventListener('focus', () => on.hover(id), { signal });
        button.addEventListener('pointerleave', () => on.hover(null), { signal });
        button.addEventListener('blur', () => on.hover(null), { signal });
        button.addEventListener('click', () => select(id), { signal });
        const slot = doc.createElement('li');
        slot.append(button);
        if (usable(id) || targetable(id)) {
          const useOn = doc.createElement('button');
          useOn.type = 'button';
          useOn.className = 'inventory-use-on';
          useOn.textContent = 'Use on…';
          useOn.setAttribute('aria-label', `Use ${itemName(id)} on…`);
          useOn.addEventListener('click', () => hold(id), { signal });
          slot.append(useOn);
        }
        if (on.inspect) {
          const inspect = doc.createElement('button');
          inspect.type = 'button';
          inspect.className = 'inventory-inspect';
          inspect.setAttribute('aria-label', `Inspect ${itemName(id)}`);
          const label = doc.createElement('span');
          label.textContent = 'Inspect';
          inspect.append(icon(doc, LOUPE), label);
          inspect.addEventListener(
            'click',
            () => {
              on.click?.();
              close();
              on.inspect!(id);
            },
            { signal },
          );
          slot.append(inspect);
        }
        return slot;
      }),
    );
    empty.hidden = carried.length > 0;
    badge.textContent = String(carried.length);
    badge.hidden = carried.length === 0;
    const items = carried.length === 1 ? '1 item' : `${carried.length} items`;
    bag.setAttribute('aria-label', `Inventory, ${items}`);
    bag.title = 'Inventory';
    held.hidden = selected === null;
    if (map) {
      const phoneMode = hasWorldMap();
      map.hidden = !phoneMode && (mapItem === null || !carried.includes(mapItem));
      element.classList.toggle('inventory-has-map', !map.hidden);
      const label = phoneMode ? 'Phone' : mapItem !== null ? itemName(mapItem) : 'Map';
      map.setAttribute('aria-label', label);
      const opened = !phoneMode && mapItem !== null && opensRoom(mapItem, session.state.room);
      map.title = opened ? `Close the ${label.toLowerCase()} (M)` : `${label} (M)`;
      map.setAttribute('aria-pressed', String(opened));
      if (mapIconPath) mapIconPath.setAttribute('d', phoneMode ? PHONE : MAP);
    }
    if (selected !== null) {
      applyPicture(heldIcon, selected, signal);
      heldName.textContent = `Use ${itemName(selected)} on…`;
      putAway.setAttribute('aria-label', `Put away ${itemName(selected)}`);
    }
  };
  /** The bag glows: something new went into it, or something it holds changed. */
  function flash(item?: string) {
    const glowing = item !== undefined && item === mapItem && map ? [bag, map] : [bag];
    for (const button of glowing) {
      button.classList.remove('inventory-new');
      void button.offsetWidth;
      button.classList.add('inventory-new');
    }
    if (item !== undefined && !isOpen()) {
      fresh.add(item);
      render();
    }
  }
  render();
  session.subscribe((event) => {
    if (event.type === 'roomChanged') {
      close();
      render();
    }
    if (event.type === 'pickedUp' || event.type === 'itemAdded') flash(event.item);
    if (
      event.type === 'pickedUp' ||
      event.type === 'itemAdded' ||
      event.type === 'itemRemoved' ||
      event.type === 'selected'
    ) {
      render();
    }
  });
  return { element, close, flash, bag, map };
}

function icon(doc: Document, d: string): SVGSVGElement {
  const svg = doc.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  const path = doc.createElementNS(SVG, 'path');
  path.setAttribute('d', d);
  svg.append(path);
  return svg;
}
