import type { AudioChannel, SoundPlayer } from '../audio';
import { type CharacterAiStore, createCharacterAiSection } from './characterAi';
import type { FeedbackView } from './feedback';
import { remember, remembered } from './remember';

const SVG = 'http://www.w3.org/2000/svg';
/** A speaker, on a 24 unit grid, with sound waves (on) or a cross (muted). */
const SPEAKER = 'M4 9h4l5-4v14l-5-4H4z';
const WAVES = 'M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12';
const CROSS = 'M16 9l6 6M22 9l-6 6';
/** Three horizontal slider bars on a 24 unit grid, for audio settings. */
const SLIDER_TRACKS = 'M4 7h4M12 7h8M4 12h10M18 12h2M4 17h6M14 17h6';
const SLIDER_KNOBS: readonly [number, number][] = [
  [10, 7],
  [16, 12],
  [12, 17],
];

/** Where the player's audio preferences are kept (the browser's localStorage). */
export const MUTED_KEY = 'punland.muted';
export const VOLUME_KEYS: Record<AudioChannel, string> = {
  music: 'punland.volume.music',
  ambience: 'punland.volume.ambience',
  sfx: 'punland.volume.sfx',
};
export const VOICES_KEY = 'punland.voices';

const CHANNELS: readonly { channel: AudioChannel; label: string }[] = [
  { channel: 'music', label: 'Music' },
  { channel: 'ambience', label: 'Ambience' },
  { channel: 'sfx', label: 'SFX' },
];

export interface MuteToggle {
  readonly element: HTMLButtonElement;
  /** The Settings button and its menu: audio (channel sliders, voice blips) and the Character AI. */
  readonly settings: HTMLElement;
}

type AudioControlPlayer = Pick<
  SoundPlayer,
  'muted' | 'setMuted' | 'volume' | 'setVolume' | 'voicesEnabled' | 'setVoicesEnabled'
>;

let nextPopoverId = 0;

function readStoredVolume(doc: Document, channel: AudioChannel): number | null {
  const raw = remembered(doc, VOLUME_KEYS[channel]);
  if (raw === null) return null;
  const parsed = Number(raw);
  if (!Number.isFinite(parsed)) return null;
  return Math.min(1, Math.max(0, parsed));
}

/**
 * A button that turns the game's sound off and on again, beside the full-screen button, with a
 * Settings button that opens a compact menu: Music, Ambience, SFX volume and character voice blips,
 * and, given a store, which AI answers the characters. All choices are kept for the next visit.
 * It ends with a link to the title screen's "Your data" (download or delete it).
 */
export function createMuteToggle(
  doc: Document,
  player: AudioControlPlayer,
  ai?: CharacterAiStore,
  /** The feedback report, whose section (Send feedback, Share play data) closes the menu. */
  feedback?: FeedbackView,
): MuteToggle {
  const element = doc.createElement('button');
  element.type = 'button';
  element.className = 'mute-toggle';
  const icon = doc.createElementNS(SVG, 'svg');
  icon.setAttribute('viewBox', '0 0 24 24');
  icon.setAttribute('aria-hidden', 'true');
  const speaker = doc.createElementNS(SVG, 'path');
  speaker.setAttribute('d', SPEAKER);
  const mark = doc.createElementNS(SVG, 'path');
  icon.append(speaker, mark);
  element.append(icon);
  const update = () => {
    const muted = player.muted();
    // A toggle button: its name stays, aria-pressed says whether the sound is off.
    element.setAttribute('aria-label', 'Mute');
    element.title = muted ? 'Sound off' : 'Sound on';
    element.setAttribute('aria-pressed', String(muted));
    mark.setAttribute('d', muted ? CROSS : WAVES);
  };
  if (remembered(doc, MUTED_KEY) === 'true') player.setMuted(true);
  element.addEventListener('click', () => {
    player.setMuted(!player.muted());
    remember(doc, MUTED_KEY, String(player.muted()));
    update();
  });
  update();

  // Restore persisted per-channel volumes and voice-blips preference before building the popover.
  for (const { channel } of CHANNELS) {
    const stored = readStoredVolume(doc, channel);
    if (stored !== null) player.setVolume?.(channel, stored);
  }
  const storedVoices = remembered(doc, VOICES_KEY);
  if (storedVoices === 'false') player.setVoicesEnabled?.(false);
  else if (storedVoices === 'true') player.setVoicesEnabled?.(true);

  const settings = doc.createElement('div');
  settings.className = 'audio-settings';

  const popoverId = `audio-settings-popover-${++nextPopoverId}`;
  const toggle = doc.createElement('button');
  toggle.type = 'button';
  toggle.className = 'audio-settings-toggle';
  toggle.setAttribute('aria-label', 'Settings');
  toggle.title = 'Settings';
  toggle.setAttribute('aria-expanded', 'false');
  toggle.setAttribute('aria-controls', popoverId);
  const slidersIcon = doc.createElementNS(SVG, 'svg');
  slidersIcon.setAttribute('viewBox', '0 0 24 24');
  slidersIcon.setAttribute('aria-hidden', 'true');
  const tracks = doc.createElementNS(SVG, 'path');
  tracks.setAttribute('d', SLIDER_TRACKS);
  slidersIcon.append(tracks);
  for (const [cx, cy] of SLIDER_KNOBS) {
    const knob = doc.createElementNS(SVG, 'circle');
    knob.setAttribute('cx', String(cx));
    knob.setAttribute('cy', String(cy));
    knob.setAttribute('r', '2');
    slidersIcon.append(knob);
  }
  toggle.append(slidersIcon);

  const popover = doc.createElement('section');
  popover.id = popoverId;
  popover.className = 'audio-settings-popover';
  popover.setAttribute('role', 'region');
  popover.setAttribute('aria-label', 'Settings');
  popover.hidden = true;

  const heading = doc.createElement('p');
  heading.className = 'audio-settings-title';
  heading.textContent = 'Audio';
  popover.append(heading);

  let firstSlider: HTMLInputElement | null = null;
  for (const { channel, label } of CHANNELS) {
    const row = doc.createElement('label');
    row.className = 'audio-settings-row';

    const head = doc.createElement('span');
    head.className = 'audio-settings-head';
    const name = doc.createElement('span');
    name.className = 'audio-settings-label';
    name.textContent = label;
    const readout = doc.createElement('span');
    readout.className = 'audio-settings-value';

    const slider = doc.createElement('input');
    slider.type = 'range';
    slider.className = 'audio-settings-slider';
    slider.min = '0';
    slider.max = '100';
    slider.step = '1';
    slider.dataset.channel = channel;
    slider.setAttribute('aria-label', `${label} volume`);

    const syncSlider = (value: number) => {
      const pct = Math.round(Math.min(1, Math.max(0, value)) * 100);
      slider.value = String(pct);
      readout.textContent = `${pct}%`;
      slider.style.setProperty('--fill', `${pct}%`);
    };
    syncSlider(player.volume?.(channel) ?? 1);

    const onChange = () => {
      const next = Math.min(1, Math.max(0, Number(slider.value) / 100));
      player.setVolume?.(channel, next);
      remember(doc, VOLUME_KEYS[channel], String(next));
      syncSlider(next);
    };
    slider.addEventListener('input', onChange);
    slider.addEventListener('change', onChange);

    head.append(name, readout);
    row.append(head, slider);
    popover.append(row);
    if (!firstSlider) firstSlider = slider;
  }

  const divider = doc.createElement('hr');
  divider.className = 'audio-settings-divider';

  const voiceRow = doc.createElement('label');
  voiceRow.className = 'audio-settings-voice';
  const voiceBox = doc.createElement('input');
  voiceBox.type = 'checkbox';
  voiceBox.className = 'audio-settings-checkbox';
  voiceBox.checked = player.voicesEnabled?.() ?? true;
  voiceBox.addEventListener('change', () => {
    player.setVoicesEnabled?.(voiceBox.checked);
    remember(doc, VOICES_KEY, String(voiceBox.checked));
  });
  const voiceText = doc.createElement('span');
  voiceText.textContent = 'Voice blips';
  voiceRow.append(voiceBox, voiceText);

  popover.append(divider, voiceRow);
  const characterAi = ai ? createCharacterAiSection(doc, ai) : null;
  if (characterAi) {
    const aiDivider = doc.createElement('hr');
    aiDivider.className = 'audio-settings-divider';
    popover.append(aiDivider, characterAi.element);
  }
  if (feedback) {
    const feedbackDivider = doc.createElement('hr');
    feedbackDivider.className = 'audio-settings-divider';
    popover.append(feedbackDivider, feedback.section);
  }
  const dataDivider = doc.createElement('hr');
  dataDivider.className = 'audio-settings-divider';
  const yourData = doc.createElement('a');
  yourData.className = 'your-data-link';
  // A page load, not a dialog here: it ends the game, whose autosave would bring deleted data back.
  // The address is services/accountData.ts's YOUR_DATA, which this layer can't import.
  yourData.href = '/?your-data';
  yourData.textContent = 'Your data…';
  popover.append(dataDivider, yourData);
  settings.append(toggle, popover);

  let open = false;
  const setOpen = (next: boolean, restoreFocus = false) => {
    if (open === next) return;
    open = next;
    popover.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    if (open) {
      characterAi?.refresh();
      firstSlider?.focus();
    }
    else if (restoreFocus) toggle.focus();
  };

  toggle.addEventListener('click', () => setOpen(!open));
  feedback?.section.querySelector('.feedback-open')?.addEventListener('click', () => setOpen(false));

  doc.addEventListener('keydown', (event) => {
    if (!open || event.key !== 'Escape') return;
    event.stopPropagation();
    setOpen(false, true);
  });

  const closeIfOutside = (event: Event) => {
    if (!open) return;
    const target = event.target as Node | null;
    if (target && (toggle.contains(target) || popover.contains(target))) return;
    setOpen(false);
  };
  doc.addEventListener('pointerdown', closeIfOutside, true);
  doc.addEventListener('click', closeIfOutside);

  return { element, settings };
}

