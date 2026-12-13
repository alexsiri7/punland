/** What a feedback report came to: sent, refused for the day, or not delivered. */
export type FeedbackOutcome = 'sent' | 'limit' | 'failed';

/** Sends the player's feedback and keeps their "Share play data" choice (app/telemetry.ts). */
export interface FeedbackSender {
  sharing(): boolean;
  setSharing(on: boolean): void;
  /** `withGame`: where the player is in the game, their recent actions and their save go along. */
  send(message: string, withGame: boolean): Promise<FeedbackOutcome>;
}

export const FEEDBACK_MAX = 4000;

const SAID: Record<FeedbackOutcome, string> = {
  sent: 'Thanks! Your feedback was sent.',
  limit: "That's a lot of feedback for one day. Thank you! Try again tomorrow.",
  failed: "Couldn't send it just now. Please try again in a moment.",
};

export interface FeedbackView {
  /** The report dialog, over everything else while it is open. */
  readonly element: HTMLElement;
  /** The Settings menu's Feedback section: Send feedback, and Share play data. */
  readonly section: HTMLElement;
  open(): void;
  isOpen(): boolean;
}

/**
 * The feedback report (telemetry spec, "Feedback"): a dialog where the player writes what is on
 * their mind, with where they are in the game going along unless they untick it, and the
 * Settings menu's section that opens it and holds the "Share play data" choice.
 */
export function createFeedbackView(doc: Document, sender: FeedbackSender, beforeOpen: () => void = () => {}): FeedbackView {
  const element = doc.createElement('div');
  element.className = 'band-name-view feedback-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');

  const sheet = doc.createElement('div');
  sheet.className = 'band-name-sheet feedback-sheet';

  const title = doc.createElement('h2');
  title.className = 'band-name-title';
  title.id = 'feedback-title';
  title.textContent = 'Send feedback';
  element.setAttribute('aria-labelledby', title.id);

  const hint = doc.createElement('p');
  hint.className = 'band-name-hint';
  hint.textContent = 'Stuck, found a bug, or loved something? Tell us.';

  const form = doc.createElement('form');
  form.className = 'band-name-form';
  form.noValidate = true;

  const text = doc.createElement('textarea');
  text.className = 'band-name-input feedback-text';
  text.maxLength = FEEDBACK_MAX;
  text.rows = 5;
  text.placeholder = "I can't work out how to…";
  text.setAttribute('aria-label', 'Your feedback');

  const withGameRow = doc.createElement('label');
  withGameRow.className = 'feedback-check';
  const withGame = doc.createElement('input');
  withGame.type = 'checkbox';
  withGame.checked = true;
  const withGameText = doc.createElement('span');
  withGameText.textContent = 'Include where I am in the game';
  withGameRow.append(withGame, withGameText);

  const status = doc.createElement('p');
  status.className = 'band-name-error feedback-status';
  status.setAttribute('role', 'status');
  status.hidden = true;

  const actions = doc.createElement('div');
  actions.className = 'band-name-actions';
  const cancel = doc.createElement('button');
  cancel.type = 'button';
  cancel.className = 'band-name-cancel';
  cancel.textContent = 'Close';
  const send = doc.createElement('button');
  send.type = 'submit';
  send.className = 'band-name-save';
  send.textContent = 'Send';
  actions.append(cancel, send);

  form.append(text, withGameRow, status, actions);
  sheet.append(title, hint, form);
  element.append(sheet);

  const say = (line: string | null) => {
    status.textContent = line ?? '';
    status.hidden = line === null;
  };
  let opener: HTMLElement | null = null;
  const close = () => {
    element.hidden = true;
    opener?.focus();
    opener = null;
  };
  const open = () => {
    beforeOpen();
    opener = doc.activeElement instanceof HTMLElement ? doc.activeElement : null;
    say(null);
    send.disabled = false;
    element.hidden = false;
    text.focus();
  };

  cancel.addEventListener('click', close);
  text.addEventListener('input', () => say(null));
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    const message = text.value.trim();
    if (!message) {
      say('Write something first.');
      text.focus();
      return;
    }
    send.disabled = true;
    say('Sending…');
    void sender.send(message, withGame.checked).then((outcome) => {
      say(SAID[outcome]);
      send.disabled = false;
      if (outcome === 'sent') text.value = '';
    });
  });

  // Nothing behind it takes a click or the Escape key.
  element.addEventListener('click', (event) => event.stopPropagation());
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      close();
    },
    true,
  );

  const section = doc.createElement('section');
  section.className = 'feedback-settings';
  section.setAttribute('aria-label', 'Feedback');
  const heading = doc.createElement('p');
  heading.className = 'audio-settings-title';
  heading.textContent = 'Feedback';
  const report = doc.createElement('button');
  report.type = 'button';
  report.className = 'feedback-open';
  report.textContent = 'Send feedback…';
  report.addEventListener('click', open);
  const shareRow = doc.createElement('label');
  shareRow.className = 'audio-settings-voice';
  const share = doc.createElement('input');
  share.type = 'checkbox';
  share.className = 'audio-settings-checkbox';
  share.checked = sender.sharing();
  share.addEventListener('change', () => sender.setSharing(share.checked));
  const shareText = doc.createElement('span');
  shareText.textContent = 'Share play data';
  shareText.title = 'What you do in the game, to find where players get stuck. Never your email.';
  shareRow.append(share, shareText);
  section.append(heading, report, shareRow);

  return { element, section, open, isOpen: () => !element.hidden };
}
