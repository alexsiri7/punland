import type { World } from '../../domain';

export interface WorldSwitcher {
  readonly element: HTMLElement;
  /** Flashes the worlds that hold news (`data-new`), and stops flashing the rest. */
  mark(ids: ReadonlySet<string>): void;
  destroy(): void;
}

/**
 * The street / online / dream switcher in the UI bar (worlds spec, "Switching worlds"): a
 * button per world. A world `isUnlocked` doesn't pass is locked: its button is disabled and says
 * why in its description.
 */
export function createWorldSwitcher(
  doc: Document,
  worlds: readonly World[],
  current: string,
  isUnlocked: (world: World) => boolean,
  on: { enter(world: World): void },
): WorldSwitcher {
  const nav = doc.createElement('nav');
  nav.className = 'worlds';
  nav.setAttribute('aria-label', 'Worlds');
  const listening = new AbortController();
  for (const world of worlds) {
    const button = doc.createElement('button');
    button.type = 'button';
    button.textContent = world.name;
    button.dataset.world = world.id;
    if (world.id === current) button.setAttribute('aria-current', 'true');
    if (!isUnlocked(world)) {
      button.disabled = true;
      const why = doc.createElement('span');
      why.id = `world-locked-${world.id}`;
      why.hidden = true;
      why.textContent = `Locked: ${world.locked}`;
      button.setAttribute('aria-describedby', why.id);
      nav.append(why);
    }
    button.addEventListener(
      'click',
      () => {
        if (world.id !== current) on.enter(world);
      },
      { signal: listening.signal },
    );
    nav.append(button);
  }
  return {
    element: nav,
    mark(ids) {
      for (const button of nav.querySelectorAll<HTMLButtonElement>('button[data-world]')) {
        button.toggleAttribute('data-new', ids.has(button.dataset.world!));
      }
    },
    destroy() {
      listening.abort();
      nav.remove();
    },
  };
}
