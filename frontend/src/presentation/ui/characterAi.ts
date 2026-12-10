/** One model the Character AI setting offers (issue #702; the Settings menu). */
export interface CharacterAiOption {
  readonly id: string;
  readonly label: string;
  /** True when the option can be selected on this device (ready or explicitly loadable). */
  readonly available: boolean;
  /** True when the model is supported here but must be loaded/downloaded before answering. */
  readonly loadable?: boolean;
  /** Short reason shown next to an unavailable or not-yet-loaded option. */
  readonly reason?: string;
}

/** Which model answers the characters, kept between visits (app/characterAi.ts). */
export interface CharacterAiStore {
  selected(): string;
  select(id: string): void;
  options(): Promise<readonly CharacterAiOption[]>;
  load?(id: string, onProgress?: (text: string) => void): Promise<readonly CharacterAiOption[]>;
}

export interface CharacterAiSection {
  readonly element: HTMLElement;
  /** Asks again which models this device has (the Settings menu calls it as it opens). */
  refresh(): void;
}

/**
 * The Settings menu's Character AI choice: a radio per model, the ones this device can't run
 * disabled with why, and a Load button for a model that has to be downloaded first.
 */
export function createCharacterAiSection(doc: Document, ai: CharacterAiStore): CharacterAiSection {
  const element = doc.createElement('section');
  element.className = 'character-ai';
  element.setAttribute('aria-label', 'Character AI');

  let options: readonly CharacterAiOption[] = [];
  let loadingId: string | null = null;
  let statusText = '';
  let refreshToken = 0;

  const render = () => {
    const heading = doc.createElement('p');
    heading.className = 'audio-settings-title';
    heading.textContent = 'Character AI';
    const list = doc.createElement('ul');
    list.className = 'character-ai-options';
    const current = ai.selected();
    for (const option of options) {
      const entry = doc.createElement('li');
      const label = doc.createElement('label');
      if (!option.available) label.className = 'disabled';
      const radio = doc.createElement('input');
      radio.type = 'radio';
      radio.name = 'character-ai';
      radio.value = option.id;
      radio.checked = current === option.id;
      radio.disabled = !option.available;
      radio.addEventListener('change', () => {
        if (!radio.checked) return;
        ai.select(option.id);
        render();
      });
      const text = doc.createElement('span');
      text.textContent = ` ${option.label}`;
      label.append(radio, text);
      if (option.reason) {
        const reason = doc.createElement('span');
        reason.className = 'character-ai-reason';
        reason.textContent = ` (${option.reason})`;
        label.append(reason);
      }
      entry.append(label);
      if (option.loadable && ai.load) {
        const loadBtn = doc.createElement('button');
        loadBtn.type = 'button';
        loadBtn.className = 'character-ai-load';
        loadBtn.textContent = loadingId === option.id ? 'Loading…' : 'Load';
        loadBtn.disabled = loadingId !== null;
        loadBtn.addEventListener('click', () => {
          if (loadingId !== null || !ai.load) return;
          loadingId = option.id;
          statusText = `Loading ${option.label}…`;
          render();
          void ai
            .load(option.id, (progressText) => {
              statusText = progressText;
              const statusEl = element.querySelector<HTMLElement>('.character-ai-status');
              if (statusEl) {
                statusEl.textContent = statusText;
                statusEl.hidden = !statusText;
              }
            })
            .then((updated) => {
              options = updated;
              statusText = '';
            })
            .catch((err) => {
              statusText = err instanceof Error ? err.message : String(err);
            })
            .finally(() => {
              loadingId = null;
              render();
            });
        });
        entry.append(loadBtn);
      }
      list.append(entry);
    }
    const status = doc.createElement('p');
    status.className = 'character-ai-status';
    status.textContent = statusText;
    status.hidden = statusText === '';
    element.replaceChildren(heading, list, status);
  };

  const refresh = () => {
    const token = ++refreshToken;
    void ai
      .options()
      .then((next) => {
        if (token !== refreshToken) return;
        options = next;
        render();
      })
      .catch(() => {
        // Keep the options shown if asking fails.
      });
  };

  render();
  refresh();
  return { element, refresh };
}
