import type { LookoutCallout } from '../../domain';
import type { Session } from '../session';

export interface LookoutView {
  readonly element: HTMLElement;
  /** Whether the map-view lookout overlay is open (locks the canvas behind it). */
  open(): boolean;
  /** Syncs callout flips during frame ticks without churning DOM on unchanged frames. */
  update(): void;
}

function speakerLabel(by: LookoutCallout['by']): string {
  if (by === 'cop') return 'Beet cop';
  if (by === 'baa-nksy') return 'Baa-nksy';
  return 'Paws';
}

/**
 * Non-dimming HUD overlay for Baa-nksy's 3D map-view lookout puzzle.
 * Leaves the live `scene/map` view unobstructed while offering a tactile Big Red Button
 * (`WARN BAA-NKSY!` / `Space`) and a `Step down` button (`Escape`).
 */
export function createLookoutView(
  doc: Document,
  session: Session,
  on?: { click?: () => void },
): LookoutView {
  const element = doc.createElement('div');
  element.className = 'lookout-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  element.setAttribute('aria-labelledby', 'lookout-title');

  const header = doc.createElement('header');
  header.className = 'lookout-header';

  const heading = doc.createElement('div');
  heading.className = 'lookout-heading';

  const title = doc.createElement('h2');
  title.id = 'lookout-title';
  title.className = 'lookout-title';
  title.textContent = 'Lookout Duty';

  const subtitle = doc.createElement('p');
  subtitle.className = 'lookout-subtitle';
  subtitle.textContent = "Watch the beet cop on the map. Hit the button when he's closing in on the alley.";

  heading.append(title, subtitle);

  const cancelBtn = doc.createElement('button');
  cancelBtn.type = 'button';
  cancelBtn.className = 'lookout-cancel';
  cancelBtn.textContent = 'Step down';
  cancelBtn.setAttribute('aria-label', 'Step down from lookout duty');

  header.append(heading, cancelBtn);

  const bottom = doc.createElement('div');
  bottom.className = 'lookout-bottom';

  const callout = doc.createElement('p');
  callout.className = 'lookout-callout';
  callout.setAttribute('role', 'status');
  callout.setAttribute('aria-live', 'polite');
  callout.hidden = true;

  const brb = doc.createElement('button');
  brb.type = 'button';
  brb.className = 'lookout-brb';
  brb.setAttribute('aria-label', 'Warn Baa-nksy');

  const brbLabel = doc.createElement('span');
  brbLabel.className = 'lookout-brb-label';
  brbLabel.textContent = 'WARN BAA-NKSY!';

  const brbKey = doc.createElement('span');
  brbKey.className = 'lookout-brb-key';
  brbKey.textContent = 'SPACE';

  brb.append(brbLabel, brbKey);
  bottom.append(callout, brb);
  element.append(header, bottom);

  const alert = () => {
    const lookout = session.state.lookout;
    if (!lookout || lookout.phase !== 'watching') return;
    on?.click?.();
    session.dispatch({ type: 'lookoutAlert' });
  };

  const cancel = () => {
    const lookout = session.state.lookout;
    if (!lookout || lookout.phase !== 'watching') return;
    on?.click?.();
    session.dispatch({ type: 'closeLookout' });
  };

  brb.addEventListener('click', (event) => {
    event.stopPropagation();
    alert();
  });

  cancelBtn.addEventListener('click', (event) => {
    event.stopPropagation();
    cancel();
  });

  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        cancel();
      } else if (event.code === 'Space' || event.key === ' ') {
        event.preventDefault();
        event.stopPropagation();
        alert();
      }
    },
    true,
  );

  let lastCalloutKey = '';
  let lastPhase = '';

  const render = (force = false) => {
    const lookout = session.state.lookout;
    if (!lookout) {
      element.hidden = true;
      lastCalloutKey = '';
      lastPhase = '';
      return;
    }

    const calloutKey = lookout.callout ? `${lookout.callout.by}:${lookout.callout.text}` : '';
    if (!force && !element.hidden && calloutKey === lastCalloutKey && lookout.phase === lastPhase) {
      return;
    }
    lastCalloutKey = calloutKey;
    lastPhase = lookout.phase;

    if (lookout.callout) {
      callout.textContent = `${speakerLabel(lookout.callout.by)}: “${lookout.callout.text}”`;
      callout.dataset.by = lookout.callout.by;
      callout.hidden = false;
    } else {
      callout.hidden = true;
      callout.textContent = '';
    }

    const watching = lookout.phase === 'watching';
    brb.disabled = !watching;
    brb.classList.toggle('is-pressed', lookout.phase === 'alerted');
    brb.classList.toggle('is-caught', lookout.phase === 'caught');
    brbLabel.textContent = watching
      ? 'WARN BAA-NKSY!'
      : lookout.phase === 'caught'
        ? 'BUSTED!'
        : 'SIGNAL SENT!';
    brbKey.hidden = !watching;
    cancelBtn.disabled = !watching;

    const wasHidden = element.hidden;
    element.hidden = false;
    if (wasHidden) {
      queueMicrotask(() => brb.focus());
    }
  };

  session.subscribe((event) => {
    if (event.type === 'lookoutStarted') render(true);
    else if (event.type === 'lookoutAlerted' || event.type === 'lookoutClosed') render(true);
  });

  // Sync callout flips during frame ticks without churning DOM on unchanged frames.
  session.subscribe(() => {
    if (session.state.lookout || !element.hidden) render(false);
  });

  if (session.state.lookout) render(true);

  return { element, open: () => !element.hidden, update: () => render(false) };
}
