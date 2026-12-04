export interface Callouts {
  /** Where the call-out goes: into the overlay's root, over the scene. */
  readonly element: HTMLElement;
  /** Calls out `button` with `text`: the button flashes, and the call-out points at it, for CALLOUT_MS. */
  show(button: HTMLElement, text: string): void;
}

/** How long a call-out stays up, in ms. */
export const CALLOUT_MS = 5000;

/**
 * Call-outs on buttons (progress spec, "Calling out something new"): an `announce` effect's text in
 * a short bubble by the button it names, which flashes gold. One at a time: a new call-out takes
 * the place of the one up. The bubble goes above a button in the lower half of the overlay and
 * below one in the upper half, its right edge at the button's, kept inside the overlay.
 */
export function createCallouts(doc: Document, root: () => HTMLElement): Callouts {
  const element = doc.createElement('p');
  element.className = 'callout';
  element.setAttribute('role', 'status');
  element.hidden = true;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let flashing: HTMLElement | null = null;
  const end = () => {
    element.hidden = true;
    element.textContent = '';
    flashing?.classList.remove('callout-flash');
    flashing = null;
  };
  return {
    element,
    show(button, text) {
      clearTimeout(timer);
      end();
      element.textContent = text;
      element.hidden = false;
      const area = root().getBoundingClientRect();
      const at = button.getBoundingClientRect();
      const below = at.top + at.height / 2 < area.top + area.height / 2;
      element.classList.toggle('callout-below', below);
      element.style.right = `${Math.max(4, area.right - at.right)}px`;
      element.style.top = below ? `${at.bottom - area.top + 10}px` : '';
      element.style.bottom = below ? '' : `${area.bottom - at.top + 10}px`;
      element.style.setProperty('--arrow-right', `${Math.max(8, at.width / 2 - 6)}px`);
      flashing = button;
      button.classList.add('callout-flash');
      timer = setTimeout(end, CALLOUT_MS);
    },
  };
}
