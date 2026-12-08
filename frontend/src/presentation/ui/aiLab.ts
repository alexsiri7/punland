/**
 * AI Lab view (`/?ai-lab`, dev site and local builds only; issue #701).
 *
 * Pure presentation layer: imports nothing from `services/`, `rules/`, `app/` or `three`.
 * Uses Tune Story's CSS variables in `presentation/style.css` with zero inline styles so the
 * strict CSP (`style-src 'self'`) always holds.
 */

export interface LabCharacterOption {
  id: string;
  name: string;
}

export interface LabPresetOption {
  id: string;
  label: string;
  summary: string;
}

export interface LabModelOption {
  id: string;
  label: string;
  contextWindow: number;
}

export type LabColumnStatus =
  | 'available'
  | 'downloadable'
  | 'downloading'
  | 'unavailable'
  | 'not-loaded'
  | 'app-only'
  | 'loading'
  | 'running';

export interface LabTurnView {
  turnNumber: number;
  /** Player's input text, or null for an opening turn. */
  playerLine: string | null;
  /** Character's cleaned spoken line (or empty on opening/error). */
  reply: string;
  /** Suggested next player replies. */
  options: string[];
  mood?: string | null;
  gesture?: string | null;
  /** Trigger/deal ids accepted by the backend rules. */
  fired: string[];
  choices?: Record<string, string>;
  /** Tool calls attempted by a device model that the server rejected. */
  rejectedToolCalls: string[];
  /** Approximate (or measured) prompt token count sent on this turn. */
  promptTokens: number | null;
  /** Model's context window in tokens, if known. */
  contextWindow: number | null;
  /** True when the prompt exceeded the model's context window (refused instead of truncating). */
  contextExceeded: boolean;
  /** For device models: whether JSON parsed cleanly on the client and backend `parse_answer`. */
  jsonParsed: boolean | null;
  parseError: string | null;
  /** Raw unparsed output from a device model (shown in a collapsible details block). */
  rawText: string | null;
  /** Time to first streamed token in ms, or null for non-streaming calls. */
  ttftMs: number | null;
  /** Total elapsed time in ms. */
  totalMs: number | null;
  /** Error or fallback reason message, if any. */
  error: string | null;
  /** Live partial text while streaming. */
  streaming?: boolean;
}

export interface LabColumnState {
  id: string;
  name: string;
  kind: 'server' | 'device';
  status: LabColumnStatus;
  statusLabel: string;
  contextWindow: number | null;
  lastPromptTokens: number | null;
  /** Set while downloading/loading weights (0..1 and progress text). */
  loadProgress: { progress: number; text: string } | null;
  /** Whether a Load / Download button should be offered in this column. */
  canLoad: boolean;
  loadButtonLabel: string;
  modelOptions?: readonly LabModelOption[];
  selectedModel?: string;
  turns: LabTurnView[];
}

export interface AiLabCallbacks {
  onSelectCharacter(characterId: string): void;
  onSelectPreset(presetId: string): void;
  onSend(reply: string | null): void;
  onReset(): void;
  onLoadModel(columnId: string): void;
  onSelectModel(columnId: string, modelId: string): void;
  onCopyJson(): Promise<string>;
}

export interface AiLabView {
  readonly element: HTMLElement;
  setBusy(busy: boolean): void;
  setPresetSummary(summary: string): void;
  renderColumns(columns: readonly LabColumnState[]): void;
  showCopyNotice(text: string): void;
  destroy(): void;
}

export function createAiLabView(
  doc: Document,
  config: {
    characters: readonly LabCharacterOption[];
    presets: readonly LabPresetOption[];
    initialCharacter: string;
    initialPreset: string;
  },
  callbacks: AiLabCallbacks,
): AiLabView {
  const root = doc.createElement('section');
  root.className = 'ai-lab';
  root.setAttribute('aria-label', 'AI Lab');

  // --- Header bar ---
  const header = doc.createElement('header');
  header.className = 'ai-lab-header';

  const titleWrap = doc.createElement('div');
  titleWrap.className = 'ai-lab-title-wrap';
  const heading = doc.createElement('h1');
  heading.className = 'ai-lab-title';
  heading.textContent = 'AI Lab';
  const subtitle = doc.createElement('p');
  subtitle.className = 'ai-lab-subtitle';
  subtitle.textContent = 'Compare Server, Chrome Built-in AI, WebGPU Gemma, and Android Gemini Nano 4 side by side';
  titleWrap.append(heading, subtitle);

  const headerActions = doc.createElement('div');
  headerActions.className = 'ai-lab-header-actions';

  const copyBtn = doc.createElement('button');
  copyBtn.type = 'button';
  copyBtn.className = 'ai-lab-btn ai-lab-btn-secondary';
  copyBtn.textContent = 'Copy results as JSON';

  const copyStatus = doc.createElement('span');
  copyStatus.className = 'ai-lab-copy-status';
  copyStatus.setAttribute('role', 'status');
  copyStatus.setAttribute('aria-live', 'polite');

  const resetBtn = doc.createElement('button');
  resetBtn.type = 'button';
  resetBtn.className = 'ai-lab-btn ai-lab-btn-secondary';
  resetBtn.textContent = 'Reset chat';

  const backLink = doc.createElement('a');
  backLink.className = 'ai-lab-btn ai-lab-btn-ghost';
  backLink.href = './';
  backLink.textContent = 'Back to game';

  headerActions.append(copyStatus, copyBtn, resetBtn, backLink);
  header.append(titleWrap, headerActions);

  // --- Controls bar (character + game-state preset) ---
  const controls = doc.createElement('div');
  controls.className = 'ai-lab-controls';

  const charGroup = doc.createElement('label');
  charGroup.className = 'ai-lab-field';
  const charLabel = doc.createElement('span');
  charLabel.textContent = 'Character';
  const charSelect = doc.createElement('select');
  charSelect.name = 'character';
  for (const ch of config.characters) {
    const opt = doc.createElement('option');
    opt.value = ch.id;
    opt.textContent = ch.name;
    opt.selected = ch.id === config.initialCharacter;
    charSelect.append(opt);
  }
  charGroup.append(charLabel, charSelect);

  const presetGroup = doc.createElement('label');
  presetGroup.className = 'ai-lab-field ai-lab-field-wide';
  const presetLabel = doc.createElement('span');
  presetLabel.textContent = 'Game-state preset';
  const presetSelect = doc.createElement('select');
  presetSelect.name = 'preset';
  for (const preset of config.presets) {
    const opt = doc.createElement('option');
    opt.value = preset.id;
    opt.textContent = preset.label;
    opt.selected = preset.id === config.initialPreset;
    presetSelect.append(opt);
  }
  presetGroup.append(presetLabel, presetSelect);

  const presetSummary = doc.createElement('p');
  presetSummary.className = 'ai-lab-preset-summary';
  presetSummary.textContent = config.presets.find((p) => p.id === config.initialPreset)?.summary ?? '';

  controls.append(charGroup, presetGroup, presetSummary);

  // --- Player composer ---
  const composer = doc.createElement('form');
  composer.className = 'ai-lab-composer';

  const input = doc.createElement('textarea');
  input.className = 'ai-lab-input';
  input.rows = 2;
  input.maxLength = 300;
  input.placeholder = 'Type a player line (Enter to send to every available model, Shift+Enter for a new line)…';
  input.setAttribute('aria-label', 'Player line');

  const composerActions = doc.createElement('div');
  composerActions.className = 'ai-lab-composer-actions';

  const sendBtn = doc.createElement('button');
  sendBtn.type = 'submit';
  sendBtn.className = 'ai-lab-btn ai-lab-btn-primary';
  sendBtn.textContent = 'Send to all';

  const openingBtn = doc.createElement('button');
  openingBtn.type = 'button';
  openingBtn.className = 'ai-lab-btn ai-lab-btn-secondary';
  openingBtn.textContent = 'Opening turn';
  openingBtn.title = 'Send an opening turn (reply: null) so models propose 3 ways for the cat to begin';

  composerActions.append(sendBtn, openingBtn);
  composer.append(input, composerActions);

  // --- Columns grid ---
  const grid = doc.createElement('div');
  grid.className = 'ai-lab-grid';
  grid.setAttribute('aria-label', 'Model comparison columns');

  root.append(header, controls, composer, grid);

  // --- Event wiring ---
  let busy = false;
  let copyTimer: number | null = null;

  const submitText = (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    input.value = '';
    callbacks.onSend(trimmed);
  };

  composer.addEventListener('submit', (event) => {
    event.preventDefault();
    submitText(input.value);
  });

  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      submitText(input.value);
    }
  });

  openingBtn.addEventListener('click', () => {
    if (busy) return;
    callbacks.onSend(null);
  });

  charSelect.addEventListener('change', () => {
    callbacks.onSelectCharacter(charSelect.value);
  });

  presetSelect.addEventListener('change', () => {
    callbacks.onSelectPreset(presetSelect.value);
  });

  resetBtn.addEventListener('click', () => {
    callbacks.onReset();
  });

  copyBtn.addEventListener('click', async () => {
    const notice = await callbacks.onCopyJson();
    view.showCopyNotice(notice);
  });

  const renderTurn = (turn: LabTurnView): HTMLElement => {
    const card = doc.createElement('article');
    card.className = 'ai-lab-turn';

    const metaRow = doc.createElement('div');
    metaRow.className = 'ai-lab-turn-meta';
    const turnTag = doc.createElement('span');
    turnTag.className = 'ai-lab-turn-num';
    turnTag.textContent = `Turn ${turn.turnNumber}`;
    metaRow.append(turnTag);

    const timings = doc.createElement('span');
    timings.className = 'ai-lab-timings';
    const ttftText = turn.ttftMs !== null ? `TTFT ${turn.ttftMs} ms` : 'TTFT —';
    const totalText = turn.totalMs !== null ? `Total ${turn.totalMs} ms` : turn.streaming ? 'Running…' : 'Total —';
    timings.textContent = `${ttftText} · ${totalText}`;
    metaRow.append(timings);
    card.append(metaRow);

    const playerEl = doc.createElement('p');
    playerEl.className = 'ai-lab-player-line';
    playerEl.textContent = turn.playerLine === null ? '(Opening turn — player speaks first)' : `Cat: ${turn.playerLine}`;
    card.append(playerEl);

    if (turn.promptTokens !== null) {
      const tokEl = doc.createElement('p');
      tokEl.className = turn.contextExceeded ? 'ai-lab-tokens ai-lab-tokens-over' : 'ai-lab-tokens';
      const cap = turn.contextWindow !== null ? ` / ${turn.contextWindow.toLocaleString()} ctx` : '';
      tokEl.textContent = `Prompt: ~${turn.promptTokens.toLocaleString()} tok${cap}`;
      card.append(tokEl);
    }

    if (turn.error) {
      const errEl = doc.createElement('p');
      errEl.className = 'ai-lab-error';
      errEl.setAttribute('role', 'alert');
      errEl.textContent = turn.error;
      card.append(errEl);
    }

    if (turn.jsonParsed === false) {
      const parseWarn = doc.createElement('p');
      parseWarn.className = 'ai-lab-parse-error';
      parseWarn.textContent = `JSON did not parse: ${turn.parseError ?? 'invalid answer format'}`;
      card.append(parseWarn);
    }

    if (turn.reply) {
      const replyEl = doc.createElement('p');
      replyEl.className = 'ai-lab-reply';
      replyEl.textContent = turn.reply;
      card.append(replyEl);
    } else if (turn.playerLine === null && !turn.error && !turn.streaming) {
      const emptyOpening = doc.createElement('p');
      emptyOpening.className = 'ai-lab-reply ai-lab-reply-muted';
      emptyOpening.textContent = '(Silent opening — suggested player openers below)';
      card.append(emptyOpening);
    }

    // Mood, gesture, and fired triggers
    const badges = doc.createElement('div');
    badges.className = 'ai-lab-badges';
    if (turn.mood) badges.append(makeBadge(doc, `mood: ${turn.mood}`, 'ai-lab-badge-mood'));
    if (turn.gesture) badges.append(makeBadge(doc, `gesture: ${turn.gesture}`, 'ai-lab-badge-mood'));
    for (const id of turn.fired) {
      const choice = turn.choices?.[id];
      const label = choice ? `fired: ${id} (${choice})` : `fired: ${id}`;
      badges.append(makeBadge(doc, label, 'ai-lab-badge-fired'));
    }
    for (const rejected of turn.rejectedToolCalls) {
      badges.append(makeBadge(doc, `rejected tool: ${rejected}`, 'ai-lab-badge-warn'));
    }
    if (badges.childElementCount > 0) card.append(badges);

    // Suggested replies (clickable to send as the next player turn)
    if (turn.options.length > 0) {
      const optList = doc.createElement('div');
      optList.className = 'ai-lab-options';
      for (const text of turn.options) {
        const btn = doc.createElement('button');
        btn.type = 'button';
        btn.className = 'ai-lab-option-btn';
        btn.textContent = text;
        btn.disabled = busy;
        btn.addEventListener('click', () => submitText(text));
        optList.append(btn);
      }
      card.append(optList);
    }

    // Collapsible raw output for device models (or parse failures)
    if (turn.rawText !== null) {
      const details = doc.createElement('details');
      details.className = 'ai-lab-raw';
      const summary = doc.createElement('summary');
      summary.textContent = turn.jsonParsed === false ? 'Raw output (parse failed)' : 'Raw model output';
      const pre = doc.createElement('pre');
      pre.textContent = turn.rawText;
      details.append(summary, pre);
      card.append(details);
    }

    return card;
  };

  const renderColumn = (col: LabColumnState): HTMLElement => {
    const section = doc.createElement('section');
    section.className = `ai-lab-col ai-lab-col-${col.status}`;
    section.setAttribute('data-provider', col.id);
    section.setAttribute('aria-label', col.name);

    const colHeader = doc.createElement('header');
    colHeader.className = 'ai-lab-col-header';

    const nameEl = doc.createElement('h2');
    nameEl.className = 'ai-lab-col-name';
    nameEl.textContent = col.name;

    const statusBadge = doc.createElement('span');
    statusBadge.className = `ai-lab-status ai-lab-status-${col.status}`;
    statusBadge.textContent = col.statusLabel;

    colHeader.append(nameEl, statusBadge);

    // Context & prompt size summary in header
    const meta = doc.createElement('div');
    meta.className = 'ai-lab-col-meta';
    const parts: string[] = [];
    if (col.lastPromptTokens !== null) {
      parts.push(`Prompt ~${col.lastPromptTokens.toLocaleString()} tok`);
    }
    if (col.contextWindow !== null) {
      parts.push(`Window ${col.contextWindow.toLocaleString()} tok`);
    }
    if (parts.length > 0) {
      const info = doc.createElement('span');
      info.className =
        col.lastPromptTokens !== null && col.contextWindow !== null && col.lastPromptTokens > col.contextWindow
          ? 'ai-lab-col-quota ai-lab-tokens-over'
          : 'ai-lab-col-quota';
      info.textContent = parts.join(' · ');
      meta.append(info);
    }

    // Optional model selector (e.g. WebGPU Gemma variants) + Load button
    if (col.modelOptions && col.modelOptions.length > 0) {
      const modelSelect = doc.createElement('select');
      modelSelect.className = 'ai-lab-model-select';
      modelSelect.setAttribute('aria-label', `${col.name} model`);
      modelSelect.disabled = col.status === 'loading' || col.status === 'running';
      for (const opt of col.modelOptions) {
        const optionEl = doc.createElement('option');
        optionEl.value = opt.id;
        optionEl.textContent = opt.label;
        optionEl.selected = opt.id === col.selectedModel;
        modelSelect.append(optionEl);
      }
      modelSelect.addEventListener('change', () => {
        callbacks.onSelectModel(col.id, modelSelect.value);
      });
      meta.append(modelSelect);
    }

    if (col.canLoad) {
      const loadBtn = doc.createElement('button');
      loadBtn.type = 'button';
      loadBtn.className = 'ai-lab-btn ai-lab-btn-load';
      loadBtn.textContent = col.loadButtonLabel;
      loadBtn.disabled = col.status === 'loading' || col.status === 'downloading';
      loadBtn.addEventListener('click', () => callbacks.onLoadModel(col.id));
      meta.append(loadBtn);
    }

    // Download/load progress bar
    if (col.loadProgress) {
      const progWrap = doc.createElement('div');
      progWrap.className = 'ai-lab-progress';
      const bar = doc.createElement('progress');
      bar.max = 1;
      bar.value = col.loadProgress.progress;
      const progText = doc.createElement('span');
      progText.className = 'ai-lab-progress-text';
      progText.textContent = col.loadProgress.text;
      progWrap.append(bar, progText);
      meta.append(progWrap);
    }

    const body = doc.createElement('div');
    body.className = 'ai-lab-col-body';
    if (col.turns.length === 0) {
      const empty = doc.createElement('p');
      empty.className = 'ai-lab-empty';
      if (col.status === 'app-only') {
        empty.textContent = 'App only — run inside the Capacitor Android build with AICore / Gemini Nano 4.';
      } else if (col.status === 'not-loaded') {
        empty.textContent = 'Press Load model above to download the WebGPU Gemma weights (one-time 1–3 GB download).';
      } else if (col.status === 'unavailable') {
        empty.textContent = `Not available in this environment (${col.statusLabel}).`;
      } else if (col.status === 'downloadable') {
        empty.textContent = 'Model is downloadable — press Download model above or send a line to compare.';
      } else {
        empty.textContent = 'Send a player line or click Opening turn to compare replies.';
      }
      body.append(empty);
    } else {
      for (const turn of col.turns) {
        body.append(renderTurn(turn));
      }
    }

    section.append(colHeader, meta, body);
    return section;
  };

  const view: AiLabView = {
    element: root,

    setBusy(nextBusy: boolean) {
      busy = nextBusy;
      sendBtn.disabled = busy;
      openingBtn.disabled = busy;
      charSelect.disabled = busy;
      presetSelect.disabled = busy;
      for (const btn of root.querySelectorAll<HTMLButtonElement>('.ai-lab-option-btn')) {
        btn.disabled = busy;
      }
    },

    setPresetSummary(summary: string) {
      presetSummary.textContent = summary;
    },

    renderColumns(columns: readonly LabColumnState[]) {
      grid.replaceChildren(...columns.map(renderColumn));
    },

    showCopyNotice(text: string) {
      copyStatus.textContent = text;
      if (copyTimer !== null) window.clearTimeout(copyTimer);
      copyTimer = window.setTimeout(() => {
        copyStatus.textContent = '';
        copyTimer = null;
      }, 3000);
    },

    destroy() {
      if (copyTimer !== null) window.clearTimeout(copyTimer);
      root.remove();
    },
  };

  return view;
}

function makeBadge(doc: Document, text: string, extraClass: string): HTMLSpanElement {
  const span = doc.createElement('span');
  span.className = `ai-lab-badge ${extraClass}`;
  span.textContent = text;
  return span;
}
