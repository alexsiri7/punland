/**
 * Device-first, server-fallback dialogue client (issue #702).
 *
 * Reuses the `DialogueModelProvider` contract from #701 so a selected device model (Chrome
 * Built-in AI, WebGPU Gemma, or Android Gemini Nano 4) answers turns via:
 *   POST /dialogue/prompt (use_store: true) -> device model -> POST /dialogue/evaluate (record: true)
 *
 * If the selected device model is unavailable, not loaded, errors, exceeds its context window,
 * times out, or produces unparseable output, the turn transparently falls back to `BackendDialogue`
 * (`POST /dialogue/turn`) and tags the returned `DialogueTurn` with `source` metadata for the
 * dev-only badge on the dialogue panel.
 */

import {
  type DialogueLinePreview,
  type DialogueTurn,
  type GameFacts,
  GESTURES,
  type MemorySongPick,
  type StoryAsk,
  MOODS,
  type SongPick,
  type WeekDirectorInput,
  type WeekDirectorProposal,
} from '../domain';
import type { AiLabApi, LabEvaluateRequest, LabPromptRequest } from './aiLabApi';
import {
  ContextWindowExceededError,
  type DialogueModelProvider,
  type ProviderAvailability,
  type ProviderId,
  augmentMessagesWithTools,
  estimateTokens,
  parseDeviceOutput,
} from './aiProvider';
import type { BackendDialogue } from './dialogue';

/** Default timeout for a single on-device generation before falling back to the server. */
export const DEVICE_TURN_TIMEOUT_MS = 30_000;

export const PROVIDER_ORDER: readonly ProviderId[] = ['server', 'chrome', 'webgpu', 'android'];

export const PROVIDER_LABELS: Readonly<Record<ProviderId, string>> = {
  server: 'Server',
  chrome: 'Browser',
  webgpu: 'WebGPU Gemma',
  android: 'On-device',
};

export const PROVIDER_DETAILS: Readonly<Record<ProviderId, string>> = {
  server: 'Server AI (default)',
  chrome: 'Chrome Prompt API (Gemini Nano)',
  webgpu: 'WebLLM Gemma via WebGPU',
  android: 'Android app (Gemini Nano 4)',
};

export function isProviderId(value: unknown): value is ProviderId {
  return value === 'server' || value === 'chrome' || value === 'webgpu' || value === 'android';
}

/** Crisp user-facing reason for why a provider is not ready to answer right now. */
export function availabilityReason(availability: ProviderAvailability): string | undefined {
  if (availability.state === 'available') return undefined;
  if (availability.state === 'app-only') return 'Android app only';
  if (availability.state === 'not-loaded') return 'not loaded';
  if (availability.state === 'downloadable') return 'downloadable';
  if (availability.state === 'downloading') return 'downloading';
  const match = /^not available\s*\((.+)\)$/i.exec(availability.label.trim());
  if (match?.[1]) return match[1].trim();
  return availability.label.trim() || 'unavailable';
}

function shortError(err: unknown): string {
  const raw = err instanceof Error ? err.message : String(err);
  const cleaned = raw.replace(/\s+/g, ' ').trim();
  if (!cleaned) return 'error';
  return cleaned.length > 80 ? `${cleaned.slice(0, 77)}...` : cleaned;
}

function normalizeEvaluatedTurn(raw: DialogueTurn): DialogueTurn {
  const { mood, gesture, options, ...rest } = raw;
  return {
    ...rest,
    // A reply that leaves or shows keeps its mark: the game plays it rather than sending it to the model.
    options: options.map(({ text, leave, show }) => ({
      text,
      ...(leave === true && { leave }),
      ...(typeof show === 'string' && show !== '' && { show }),
    })),
    ...(typeof mood === 'string' && (MOODS as readonly string[]).includes(mood) && { mood }),
    ...(typeof gesture === 'string' && (GESTURES as readonly string[]).includes(gesture) && { gesture }),
  };
}

export interface DeviceDialogueOptions {
  /** The game id sent to `/dialogue/prompt` and `/dialogue/evaluate` (null for Tune Story). */
  game: string | null;
  /** Optional Annie project ref when playing live from Annie on the dev site. */
  annie?: { project: string; token: string };
  /** Standard server dialogue client used when Server is selected or as fallback. */
  server: Pick<BackendDialogue, 'turn' | 'compose' | 'directWeek' | 'composeMemories' | 'tellStory'> & Partial<Pick<BackendDialogue, 'restore'>>;
  /** Dev-only backend prompt/evaluate client. */
  api: Pick<AiLabApi, 'prompt' | 'evaluate'>;
  /** Registered providers keyed by ProviderId. */
  providers: Partial<Record<ProviderId, DialogueModelProvider>>;
  /** Returns the currently selected ProviderId (e.g. from localStorage). */
  selected: () => ProviderId;
  /** Max ms to wait for on-device generation before falling back to the server. */
  timeoutMs?: number;
}

export class DeviceDialogue {
  private readonly game: string | null;
  private readonly annie?: { project: string; token: string };
  private readonly server: Pick<BackendDialogue, 'turn' | 'compose' | 'directWeek' | 'composeMemories' | 'tellStory'> & Partial<Pick<BackendDialogue, 'restore'>>;
  private readonly api: Pick<AiLabApi, 'prompt' | 'evaluate'>;
  private readonly providers: Partial<Record<ProviderId, DialogueModelProvider>>;
  private readonly selected: () => ProviderId;
  private readonly timeoutMs: number;

  constructor(options: DeviceDialogueOptions) {
    this.game = options.game;
    if (options.annie) this.annie = options.annie;
    this.server = options.server;
    this.api = options.api;
    this.providers = options.providers;
    this.selected = options.selected;
    this.timeoutMs = options.timeoutMs ?? DEVICE_TURN_TIMEOUT_MS;
  }

  async turn(
    character: string,
    reply: string | null,
    carrying: readonly string[],
    facts?: GameFacts,
    showing?: string,
    fired?: string,
    said?: string,
    stay?: boolean,
    onPartial?: (preview: DialogueLinePreview) => void,
  ): Promise<DialogueTurn> {
    const choice = this.selected();
    if (choice === 'server') {
      return this.server.turn(character, reply, carrying, facts, showing, fired, said, stay, onPartial);
    }

    const label = PROVIDER_LABELS[choice];
    const fallback = async (why: string): Promise<DialogueTurn> => {
      const serverTurn = await this.server.turn(character, reply, carrying, facts, showing, fired, said, stay, onPartial);
      return {
        ...serverTurn,
        source: { model: PROVIDER_LABELS.server, fallback: `${label}: ${why}` },
      };
    };

    const provider = this.providers[choice];
    if (!provider) return fallback('unavailable');

    let availability: ProviderAvailability;
    try {
      availability = await provider.checkAvailability();
    } catch (err) {
      return fallback(shortError(err));
    }
    if (availability.state !== 'available') {
      return fallback(availabilityReason(availability) ?? 'unavailable');
    }

    const promptReq: LabPromptRequest & { compact?: boolean } = {
      game: this.game,
      character,
      reply,
      carrying,
      ...(facts ? { state: facts } : {}),
      ...(showing ? { showing } : {}),
      ...(fired ? { fired } : {}),
      ...(said ? { said } : {}),
      ...(stay ? { stay } : {}),
      ...(this.annie ? { annie: this.annie } : {}),
      history: [],
      use_store: true,
      compact: true,
    };

    let promptRes;
    try {
      promptRes = await this.api.prompt(promptReq);
    } catch (err) {
      return fallback(shortError(err));
    }

    const deviceMessages = augmentMessagesWithTools(promptRes.messages, promptRes.tools);
    const estimatedTokens = estimateTokens(deviceMessages);

    const controller = new AbortController();
    let timedOut = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const timeoutPromise = new Promise<never>((_resolve, reject) => {
      timer = setTimeout(() => {
        timedOut = true;
        controller.abort();
        reject(new Error('timed out'));
      }, this.timeoutMs);
    });

    let rawText: string;
    try {
      const gen = await Promise.race([
        provider.generate({
          messages: deviceMessages,
          tools: promptRes.tools,
          estimatedTokens,
          signal: controller.signal,
        }),
        timeoutPromise,
      ]);
      rawText = gen.rawText;
    } catch (err) {
      if (timedOut) return fallback('timed out');
      if (err instanceof ContextWindowExceededError) {
        return fallback(`prompt too long (${err.promptTokens}/${err.contextWindow} tokens)`);
      }
      return fallback(shortError(err));
    } finally {
      if (timer !== undefined) clearTimeout(timer);
    }

    const parsed = parseDeviceOutput(rawText, promptRes.tools);
    const evalReq: LabEvaluateRequest & { compact?: boolean } = {
      ...promptReq,
      raw_text: parsed.textForEvaluate.slice(0, 16_000),
      tool_calls: parsed.toolCalls,
      record: true,
    };
    let evaluated;
    try {
      evaluated = await this.api.evaluate(evalReq);
    } catch (err) {
      return fallback(shortError(err));
    }

    if (!evaluated.parsed) {
      // What the model wrote, for the device's log (logcat's Capacitor/Console, or the browser's console).
      console.warn(`[character-ai] ${label} output did not parse:`, rawText.slice(0, 2000));
      const why = !rawText.trim() ? 'empty' : (parsed.parseError ?? 'not line + 3 options');
      return fallback(`output did not parse: ${shortError(why)}`);
    }

    return {
      ...normalizeEvaluatedTurn(evaluated.outcome),
      source: { model: label },
    };
  }

  restore(character: string, before: unknown): Promise<boolean> {
    return this.server.restore?.(character, before) ?? Promise.resolve(false);
  }

  compose(picks: readonly SongPick[], facts: GameFacts): Promise<string[] | null> {
    return this.server.compose(picks, facts);
  }

  directWeek(input: WeekDirectorInput, facts: GameFacts): Promise<WeekDirectorProposal | null> {
    return this.server.directWeek(input, facts);
  }

  composeMemories(
    memories: readonly MemorySongPick[],
    facts: GameFacts,
  ): Promise<{ lines: string[]; score: number } | null> {
    return this.server.composeMemories(memories, facts);
  }

  tellStory(ask: StoryAsk, facts: GameFacts): Promise<string[] | null> {
    return this.server.tellStory(ask, facts);
  }
}
