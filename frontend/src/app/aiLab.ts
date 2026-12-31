/**
 * AI Lab composition root (`app/` layer): wires Tune Story's built-in characters, game-state
 * presets, the backend lab API, the four model providers (Server, Chrome Built-in AI, WebGPU
 * Gemma, Android Gemini Nano 4), and `presentation/ui/aiLab.ts`.
 *
 * Dev site and local builds only (`__DRAFTS__`); lazy-loaded from `app/main.ts` so it never
 * adds weight to the main game bundle.
 */

import { type CharacterId, type Content, type GameFacts, type GameState, type GoalId, type ItemId, ANSWER_PREFIX, gameFacts, newGame, promptPlan } from '../domain';
import { answers, closedQuestions, helpsHere, helpsWith, openGoals, openQuestions, rankingsOf } from '../rules';
import { AiLabApi, type HistoryEntry, type LabPromptResponse } from '../services/aiLabApi';
import {
  ContextWindowExceededError,
  type DialogueModelProvider,
  type ProviderAvailability,
  augmentMessagesWithTools,
  estimateTokens,
  parseDeviceOutput,
} from '../services/aiProvider';
import { createAndroidProvider } from '../services/providerAndroid';
import { createChromeProvider } from '../services/providerChrome';
import { createServerProvider } from '../services/providerServer';
import { createWebGpuProvider } from '../services/providerWebGpu';
import {
  type AiLabView,
  type LabCharacterOption,
  type LabColumnState,
  type LabPresetOption,
  type LabTurnView,
  createAiLabView,
} from '../presentation/ui/aiLab';

export interface LabPreset extends LabPresetOption {
  buildState(content: Content): GameState;
}

/** Tune Story characters that have backend character sheets for improvised dialogue. */
export function labCharacters(content: Content): LabCharacterOption[] {
  return Object.values(content.characters)
    .filter((ch) => (ch.briefs && ch.briefs.length > 0) || (ch.triggers && ch.triggers.length > 0))
    .map((ch) => ({ id: ch.id, name: ch.name }));
}

function withItems(content: Content, base: GameState, items: readonly string[]): GameState {
  const valid = items.filter((id) => Object.hasOwn(content.items, id)) as ItemId[];
  return {
    ...base,
    inventory: {
      carried: valid,
      pickedUp: Array.from(new Set([...base.inventory.pickedUp, ...valid])),
    },
  };
}

function existingGoals(content: Content, ids: readonly string[]): GoalId[] {
  const known = new Set<string>();
  const walk = (goals: readonly { id: string; goals?: readonly { id: string; goals?: unknown }[] }[]) => {
    for (const g of goals) {
      known.add(g.id);
      if (Array.isArray(g.goals)) walk(g.goals as typeof goals);
    }
  };
  for (const act of content.acts) walk(act.goals);
  return ids.filter((id) => known.has(id)) as GoalId[];
}

function existingAct(content: Content, id: string, fallback: string): string {
  return content.acts.find((a) => a.id === id)?.id ?? fallback;
}

function existingRoom(content: Content, id: string, fallback: string): string {
  return Object.hasOwn(content.rooms, id) ? id : fallback;
}

/** Built-in game-state presets for testing characters at key points of Tune Story. */
export function buildLabPresets(): readonly LabPreset[] {
  return [
    {
      id: 'act1-start',
      label: 'Act 1 start (coach station, broken guitar)',
      summary: 'Fresh off the coach carrying the broken guitar, no map yet.',
      buildState(content) {
        const base = newGame(content);
        return withItems(content, { ...base, act: existingAct(content, 'arrive', base.act) }, ['broken-guitar']);
      },
    },
    {
      id: 'pub-broken-guitar',
      label: 'Act 1: At The Three Crows (carrying broken guitar)',
      summary: 'In Act 1 at The Three Crows carrying Broken guitar + Map; ready to talk to the crows or bartender.',
      buildState(content) {
        const base = newGame(content);
        return withItems(
          content,
          {
            ...base,
            act: existingAct(content, '1', base.act),
            room: existingRoom(content, 'opening', base.room),
            flags: { ...base.flags, 'crows-marked': true, 'crows-explained': true },
            goals: existingGoals(content, ['arrival', 'go-crows', 'meet-crows']),
            addedGoals: existingGoals(content, [
              'become-star',
              'go-crows',
              'play-crows',
              'convince-sheryl',
              'convince-edgar',
              'convince-russell',
            ]),
          },
          ['broken-guitar', 'map'],
        );
      },
    },
    {
      id: 'after-sheryl-broken',
      label: 'Act 1: Sheryl saw broken guitar (fix-guitar open)',
      summary: 'Talked to the crows; carrying Broken guitar + Map; "Fix the guitar" is active.',
      buildState(content) {
        const base = newGame(content);
        return withItems(
          content,
          {
            ...base,
            act: existingAct(content, '1', base.act),
            room: existingRoom(content, 'opening', base.room),
            flags: {
              ...base.flags,
              'crows-marked': true,
              'crows-explained': true,
              'talked-sheryl-caw': true,
              'talked-second-crow': true,
              'talked-third-crow': true,
            },
            goals: existingGoals(content, ['arrival', 'go-crows', 'meet-crows']),
            addedGoals: existingGoals(content, [
              'become-star',
              'go-crows',
              'play-crows',
              'convince-sheryl',
              'fix-guitar',
              'convince-edgar',
              'own-song',
              'convince-russell',
              'lives-here',
            ]),
            fired: ['sheryl-caw/saw-broken-guitar'],
          },
          ['broken-guitar', 'map'],
        );
      },
    },
    {
      id: 'mayor-needs-string',
      label: 'Act 1: Mayor / shop (repair ticket, needs mane string)',
      summary: 'Left guitar with Mr P. Ano (carrying Repair ticket + Map); looking for a mane hair string.',
      buildState(content) {
        const base = newGame(content);
        return withItems(
          content,
          {
            ...base,
            act: existingAct(content, '1', base.act),
            flags: {
              ...base.flags,
              'crows-marked': true,
              'crows-explained': true,
              'talked-sheryl-caw': true,
              'guitar-at-shop': true,
              'string-sold-out': true,
            },
            goals: existingGoals(content, ['arrival', 'go-crows', 'meet-crows']),
            addedGoals: existingGoals(content, [
              'become-star',
              'go-crows',
              'play-crows',
              'convince-sheryl',
              'fix-guitar',
              'new-string',
            ]),
            fired: ['sheryl-caw/saw-broken-guitar', 'shop-owner/took-guitar'],
          },
          ['repair-ticket', 'map'],
        );
      },
    },
    {
      id: 'fixed-guitar-and-song',
      label: 'Act 1: Carrying fixed guitar & song (ready to win crows)',
      summary: 'Guitar is mended with the Mayor’s hair; carrying Guitar + Song Master’s song + Map.',
      buildState(content) {
        const base = newGame(content);
        return withItems(
          content,
          {
            ...base,
            act: existingAct(content, '1', base.act),
            room: existingRoom(content, 'opening', base.room),
            flags: {
              ...base.flags,
              'crows-marked': true,
              'crows-explained': true,
              'talked-sheryl-caw': true,
              'talked-second-crow': true,
              'talked-third-crow': true,
              'mane-given': true,
            },
            goals: existingGoals(content, ['arrival', 'go-crows', 'meet-crows', 'fix-guitar', 'new-string', 'shop-mend']),
            addedGoals: existingGoals(content, [
              'become-star',
              'go-crows',
              'play-crows',
              'convince-sheryl',
              'working-guitar',
              'convince-edgar',
              'own-song',
              'convince-russell',
              'lives-here',
            ]),
            fired: ['sheryl-caw/saw-broken-guitar', 'mayor/gave-mane', 'shop-owner/mended-guitar'],
          },
          ['guitar', 'master-song', 'map'],
        );
      },
    },
    {
      id: 'act2-after-show',
      label: 'Act 2: After first show (carrying guitar)',
      summary: 'First show played; Act 2 started, looking for a band.',
      buildState(content) {
        const base = newGame(content);
        return withItems(
          content,
          {
            ...base,
            act: existingAct(content, '2', base.act),
            room: existingRoom(content, 'opening', base.room),
            flags: {
              ...base.flags,
              'crows-marked': true,
              'crows-explained': true,
              'mane-given': true,
              'first-show-played': true,
            },
            pastGoals: existingGoals(content, ['working-guitar', 'own-song', 'lives-here', 'first-show']),
          },
          ['guitar', 'map'],
        );
      },
    },
  ];
}

export function buildLabFacts(content: Content, state: GameState, characterId: string): GameFacts {
  const facts = gameFacts(
    content,
    state,
    openQuestions(content, state).map((q) => q.id),
    closedQuestions(content, state).map((q) => q.id),
    {
      open: openGoals(content, state),
      helps: helpsWith(content, state, characterId as CharacterId),
      here: helpsHere(content, state),
      character: characterId,
    },
    rankingsOf(content, state),
  );
  const canGive = answers(content, state, characterId).map(({ id }) => id.slice(ANSWER_PREFIX.length));
  const plan = promptPlan(content, state, characterId, facts, canGive);
  return plan ? { ...facts, plan } : facts;
}

interface ColumnRuntime {
  provider: DialogueModelProvider;
  availability: ProviderAvailability;
  state: LabColumnState;
  history: HistoryEntry[];
  settled: string[] | null;
}

export interface MountAiLabOptions {
  api?: AiLabApi;
  providers?: readonly DialogueModelProvider[];
  presets?: readonly LabPreset[];
  copyText?: (text: string) => Promise<void>;
}

export interface MountedAiLab {
  readonly view: AiLabView;
  readonly ready: Promise<void>;
  exportResults(): Record<string, unknown>;
  destroy(): void;
}

function normalizeFired(fired: string | string[] | null | undefined): string[] {
  if (!fired) return [];
  return Array.isArray(fired) ? fired : [fired];
}

export function mountAiLab(
  container: HTMLElement,
  content: Content,
  options: MountAiLabOptions = {},
): MountedAiLab {
  const doc = container.ownerDocument;
  const api = options.api ?? new AiLabApi();
  const presets = options.presets ?? buildLabPresets();
  const characters = labCharacters(content);
  const providers = options.providers ?? [
    createServerProvider(),
    createChromeProvider(),
    createWebGpuProvider(),
    createAndroidProvider(),
  ];

  let characterId = characters.find((c) => c.id === 'bartender')?.id ?? characters[0]?.id ?? 'bartender';
  let presetId = presets.find((p) => p.id === 'pub-broken-guitar')?.id ?? presets[0]!.id;
  let turnCounter = 0;

  const currentPreset = () => presets.find((p) => p.id === presetId) ?? presets[0]!;

  const columns: ColumnRuntime[] = providers.map((provider) => ({
    provider,
    availability: { state: 'unavailable', label: 'checking…' },
    history: [],
    settled: null,
    state: {
      id: provider.id,
      name: provider.name,
      kind: provider.kind,
      status: 'unavailable',
      statusLabel: 'checking…',
      contextWindow: null,
      lastPromptTokens: null,
      loadProgress: null,
      canLoad: false,
      loadButtonLabel: 'Load model',
      ...(provider.modelOptions ? { modelOptions: provider.modelOptions } : {}),
      ...(provider.selectedModel ? { selectedModel: provider.selectedModel() } : {}),
      turns: [],
    },
  }));

  const applyAvailability = (col: ColumnRuntime, avail: ProviderAvailability) => {
    col.availability = avail;
    col.state.status = avail.state;
    col.state.statusLabel = avail.label;
    if (avail.contextWindow !== undefined) col.state.contextWindow = avail.contextWindow;
    col.state.canLoad =
      typeof col.provider.load === 'function' && (avail.state === 'not-loaded' || avail.state === 'downloadable');
    col.state.loadButtonLabel = avail.state === 'downloadable' ? 'Download model' : 'Load model';
    if (col.provider.selectedModel) col.state.selectedModel = col.provider.selectedModel();
  };

  const render = () => {
    view.renderColumns(columns.map((c) => ({ ...c.state, turns: [...c.state.turns] })));
  };

  const resetConversations = () => {
    turnCounter = 0;
    for (const col of columns) {
      col.history = [];
      col.settled = null;
      col.state.turns = [];
      col.state.lastPromptTokens = null;
    }
    render();
  };

  const runServerColumn = async (
    col: ColumnRuntime,
    turnNumber: number,
    reply: string | null,
    state: GameState,
    facts: GameFacts,
  ) => {
    const turnView: LabTurnView = {
      turnNumber,
      playerLine: reply,
      reply: '',
      options: [],
      fired: [],
      rejectedToolCalls: [],
      promptTokens: null,
      contextWindow: col.state.contextWindow,
      contextExceeded: false,
      jsonParsed: null,
      parseError: null,
      rawText: null,
      ttftMs: null,
      totalMs: null,
      error: null,
      streaming: true,
    };
    col.state.turns.push(turnView);
    col.state.status = 'running';
    col.state.statusLabel = 'running…';
    render();

    try {
      // Fetch stateless prompt in parallel solely to report the server prompt's approximate token count.
      const promptPromise: Promise<LabPromptResponse | null> = api
        .prompt({
          character: characterId,
          reply,
          carrying: state.inventory.carried,
          state: facts,
          history: col.history,
          settled: col.settled,
        })
        .catch(() => null);

      const [{ turn, totalMs }, promptInfo] = await Promise.all([
        api.serverTurn(characterId, reply, state.inventory.carried, facts),
        promptPromise,
      ]);

      if (promptInfo) {
        const tokens = estimateTokens(promptInfo.messages);
        turnView.promptTokens = tokens;
        col.state.lastPromptTokens = tokens;
        col.settled = promptInfo.settled ?? col.settled;
      }

      turnView.reply = turn.line;
      turnView.options = turn.options.map((o) => o.text);
      turnView.mood = turn.mood ?? null;
      turnView.gesture = turn.gesture ?? null;
      turnView.fired = normalizeFired(turn.fired);
      if (turn.choices) turnView.choices = turn.choices;
      turnView.totalMs = totalMs;
      turnView.streaming = false;
      if (turn.reason) {
        turnView.error = `Fallback (${turn.reason})`;
      }
      if (reply !== null) {
        col.history = [...col.history, { speaker: 'cat', text: reply }, { speaker: 'character', text: turn.line }];
      }
    } catch (err) {
      turnView.streaming = false;
      turnView.error = err instanceof Error ? err.message : String(err);
      // A failed turn can leave the model unloaded (the GPU dropped it): ask again, so Load comes back.
      try {
        col.availability = await col.provider.checkAvailability();
      } catch {
        // Keep the last availability.
      }
    } finally {
      applyAvailability(col, col.availability);
      render();
    }
  };

  const runDeviceColumn = async (
    col: ColumnRuntime,
    turnNumber: number,
    reply: string | null,
    state: GameState,
    facts: GameFacts,
  ) => {
    const turnView: LabTurnView = {
      turnNumber,
      playerLine: reply,
      reply: '',
      options: [],
      fired: [],
      rejectedToolCalls: [],
      promptTokens: null,
      contextWindow: col.state.contextWindow,
      contextExceeded: false,
      jsonParsed: null,
      parseError: null,
      rawText: null,
      ttftMs: null,
      totalMs: null,
      error: null,
      streaming: true,
    };
    col.state.turns.push(turnView);
    col.state.status = 'running';
    col.state.statusLabel = 'running…';
    render();

    try {
      const promptRes = await api.prompt({
        character: characterId,
        reply,
        carrying: state.inventory.carried,
        state: facts,
        history: col.history,
        settled: col.settled,
      });

      const deviceMessages = augmentMessagesWithTools(promptRes.messages, promptRes.tools);
      const estimated = estimateTokens(deviceMessages);
      turnView.promptTokens = estimated;
      col.state.lastPromptTokens = estimated;

      if (col.state.contextWindow !== null && estimated > col.state.contextWindow) {
        turnView.contextWindow = col.state.contextWindow;
        turnView.contextExceeded = true;
        throw new ContextWindowExceededError(estimated, col.state.contextWindow);
      }
      render();

      const generated = await col.provider.generate({
        messages: deviceMessages,
        tools: promptRes.tools,
        estimatedTokens: estimated,
        onChunk(partial) {
          turnView.rawText = partial;
          render();
        },
      });

      if (generated.contextWindow !== undefined) {
        col.state.contextWindow = generated.contextWindow;
        turnView.contextWindow = generated.contextWindow;
      }
      if (generated.inputUsage !== undefined) {
        turnView.promptTokens = generated.inputUsage;
        col.state.lastPromptTokens = generated.inputUsage;
      }

      turnView.rawText = generated.rawText;
      turnView.ttftMs = generated.ttftMs;
      turnView.totalMs = generated.totalMs;

      const clientParsed = parseDeviceOutput(generated.rawText, promptRes.tools);
      const evaluated = await api.evaluate({
        character: characterId,
        reply,
        carrying: state.inventory.carried,
        state: facts,
        history: col.history,
        settled: col.settled,
        raw_text: clientParsed.textForEvaluate,
        tool_calls: clientParsed.toolCalls,
      });

      turnView.jsonParsed = clientParsed.jsonParsed && evaluated.parsed;
      turnView.parseError = !clientParsed.jsonParsed
        ? clientParsed.parseError
        : !evaluated.parsed
          ? 'JSON parsed but did not match the expected {line, options[3]} shape'
          : null;
      turnView.reply = evaluated.outcome.line;
      turnView.options = evaluated.outcome.options.map((o) => o.text);
      turnView.mood = evaluated.outcome.mood ?? null;
      turnView.gesture = evaluated.outcome.gesture ?? null;
      turnView.fired = evaluated.fired;
      if (evaluated.choices) turnView.choices = evaluated.choices;
      turnView.rejectedToolCalls = evaluated.rejected_tool_calls;
      turnView.streaming = false;

      col.history = evaluated.history;
      col.settled = evaluated.settled ?? col.settled;
    } catch (err) {
      turnView.streaming = false;
      if (err instanceof ContextWindowExceededError) {
        turnView.contextExceeded = true;
        turnView.contextWindow = err.contextWindow;
        col.state.contextWindow = err.contextWindow;
        turnView.promptTokens = err.promptTokens;
        col.state.lastPromptTokens = err.promptTokens;
      }
      turnView.error = err instanceof Error ? err.message : String(err);
      // A failed turn can leave the model unloaded (the GPU dropped it): ask again, so Load comes back.
      try {
        col.availability = await col.provider.checkAvailability();
      } catch {
        // Keep the last availability.
      }
    } finally {
      applyAvailability(col, col.availability);
      render();
    }
  };

  const handleSend = async (reply: string | null) => {
    const activeColumns = columns.filter((col) => col.availability.state === 'available');
    if (activeColumns.length === 0) return;

    turnCounter += 1;
    const thisTurn = turnCounter;
    const state = currentPreset().buildState(content);
    const facts = buildLabFacts(content, state, characterId);

    view.setBusy(true);
    try {
      await Promise.all(
        activeColumns.map((col) =>
          col.provider.kind === 'server'
            ? runServerColumn(col, thisTurn, reply, state, facts)
            : runDeviceColumn(col, thisTurn, reply, state, facts),
        ),
      );
    } finally {
      view.setBusy(false);
    }
  };

  const handleLoadModel = async (columnId: string) => {
    const col = columns.find((c) => c.state.id === columnId);
    if (!col || !col.provider.load) return;
    col.state.status = 'loading';
    col.state.statusLabel = 'loading…';
    col.state.canLoad = false;
    col.state.loadProgress = { progress: 0, text: 'Starting download…' };
    render();
    try {
      const avail = await col.provider.load((progress) => {
        col.state.loadProgress = progress;
        col.state.statusLabel = `loading ${Math.round(progress.progress * 100)}%`;
        render();
      });
      col.state.loadProgress = null;
      applyAvailability(col, avail);
    } catch (err) {
      col.state.loadProgress = null;
      const message = err instanceof Error ? err.message : String(err);
      applyAvailability(col, { state: 'unavailable', label: `load failed: ${message}` });
    }
    render();
  };

  const exportResults = (): Record<string, unknown> => ({
    exportedAt: new Date().toISOString(),
    character: characterId,
    preset: presetId,
    columns: columns.map((col) => ({
      id: col.state.id,
      name: col.state.name,
      kind: col.state.kind,
      selectedModel: col.state.selectedModel ?? null,
      availability: col.availability,
      contextWindow: col.state.contextWindow,
      turns: col.state.turns,
    })),
  });

  const copyResults = async (): Promise<string> => {
    const json = JSON.stringify(exportResults(), null, 2);
    try {
      if (options.copyText) {
        await options.copyText(json);
      } else if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(json);
      } else {
        return 'Clipboard unavailable';
      }
      return 'Copied JSON!';
    } catch {
      return 'Could not copy to clipboard';
    }
  };

  const view = createAiLabView(
    doc,
    {
      characters,
      presets,
      initialCharacter: characterId,
      initialPreset: presetId,
    },
    {
      onSelectCharacter(nextId) {
        characterId = nextId;
        resetConversations();
      },
      onSelectPreset(nextId) {
        presetId = nextId;
        view.setPresetSummary(currentPreset().summary);
        resetConversations();
      },
      onSend(reply) {
        void handleSend(reply);
      },
      onReset: resetConversations,
      onLoadModel(columnId) {
        void handleLoadModel(columnId);
      },
      onSelectModel(columnId, modelId) {
        const col = columns.find((c) => c.state.id === columnId);
        if (!col || !col.provider.selectModel) return;
        col.provider.selectModel(modelId);
        void col.provider.checkAvailability().then((avail) => {
          applyAvailability(col, avail);
          render();
        });
      },
      onCopyJson: copyResults,
    },
  );

  container.replaceChildren(view.element);
  render();

  const ready = Promise.all(
    columns.map(async (col) => {
      const avail = await col.provider.checkAvailability();
      applyAvailability(col, avail);
    }),
  ).then(() => {
    render();
  });

  return {
    view,
    ready,
    exportResults,
    destroy() {
      view.destroy();
    },
  };
}
