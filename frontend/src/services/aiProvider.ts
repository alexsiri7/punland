/**
 * Shared interface and prompt/tool helpers for dialogue model providers (issue #701).
 *
 * Kept behind a small provider contract in `services/` so a later "device first, server fallback"
 * dialogue path can reuse the same providers without touching game rules or presentation.
 */

export interface ChatMessage {
  role: 'system' | 'user' | 'assistant';
  content: string;
}

export interface ToolFunctionDefinition {
  name: string;
  description?: string;
  parameters?: {
    type?: string;
    properties?: Record<string, { type?: string; enum?: readonly string[]; description?: string }>;
    required?: readonly string[];
    additionalProperties?: boolean;
  };
}

export interface ToolDefinition {
  type: 'function';
  function: ToolFunctionDefinition;
}

export interface RawToolCall {
  name: string;
  arguments: Record<string, unknown> | string;
}

export type ProviderId = 'server' | 'chrome' | 'webgpu' | 'android';

export type ProviderAvailabilityState =
  | 'available'
  | 'downloadable'
  | 'downloading'
  | 'unavailable'
  | 'not-loaded'
  | 'app-only';

export interface ProviderAvailability {
  state: ProviderAvailabilityState;
  /** Short status shown in the AI lab column header (e.g. "ready", "not available (unavailable)", "app only"). */
  label: string;
  /** Known context window in tokens, if the runtime exposes or defines one. */
  contextWindow?: number;
}

export interface LoadProgress {
  /** Fraction between 0 and 1. */
  progress: number;
  text: string;
}

export interface ProviderModelOption {
  id: string;
  label: string;
  contextWindow: number;
}

export interface ProviderGenerateInput {
  messages: readonly ChatMessage[];
  tools: readonly ToolDefinition[];
  /** Approximate prompt tokens (after adding any device tool instructions). */
  estimatedTokens: number;
  /** Optional streaming callback for partial output. */
  onChunk?: (textSoFar: string) => void;
  signal?: AbortSignal;
}

export interface ProviderGenerateResult {
  rawText: string;
  /** Time to first streamed token in ms, or null for non-streaming providers. */
  ttftMs: number | null;
  /** Total elapsed generation time in ms. */
  totalMs: number;
  /** Context window reported by the runtime (e.g. Chrome LanguageModel.inputQuota). */
  contextWindow?: number;
  /** Actual input token count reported by the runtime, if available. */
  inputUsage?: number;
}

export interface DialogueModelProvider {
  readonly id: ProviderId;
  readonly name: string;
  readonly kind: 'server' | 'device';
  /** True when the tester must press a button before downloading/loading weights (e.g. WebGPU). */
  readonly requiresExplicitLoad?: boolean;
  readonly modelOptions?: readonly ProviderModelOption[];
  selectedModel?(): string;
  selectModel?(modelId: string): void;
  checkAvailability(): Promise<ProviderAvailability>;
  load?(onProgress?: (progress: LoadProgress) => void): Promise<ProviderAvailability>;
  generate(input: ProviderGenerateInput): Promise<ProviderGenerateResult>;
}

/** Thrown when a prompt's token count exceeds an on-device model's context window instead of truncating. */
export class ContextWindowExceededError extends Error {
  readonly promptTokens: number;
  readonly contextWindow: number;

  constructor(promptTokens: number, contextWindow: number) {
    super(`Prompt (~${promptTokens} tokens) exceeds model context window (${contextWindow} tokens)`);
    this.name = 'ContextWindowExceededError';
    this.promptTokens = promptTokens;
    this.contextWindow = contextWindow;
  }
}

/**
 * Approximate prompt size in tokens (~4 chars per token plus per-message framing overhead).
 * Used to display prompt size per column and detect context-window overflows before calling a model.
 */
export function estimateTokens(messages: readonly ChatMessage[], extraText = ''): number {
  let total = 3;
  for (const msg of messages) {
    total += 4 + Math.ceil(msg.content.length / 4);
  }
  if (extraText) total += Math.ceil(extraText.length / 4);
  return total;
}

/**
 * Turns the backend's OpenAI-style tool list into JSON-output instructions for on-device models
 * that have no native tool calling.
 */
export function toolsToPromptInstructions(tools: readonly ToolDefinition[]): string {
  if (tools.length === 0) return '';
  const descriptions = tools.map((tool) => {
    const fn = tool.function;
    const props = fn.parameters?.properties ?? {};
    const fields = Object.entries(props).map(([key, schema]) => {
      const choices = schema.enum ? ` (one of: ${schema.enum.map((v) => JSON.stringify(v)).join(', ')})` : '';
      return `"${key}": <${schema.type ?? 'string'}>${choices}`;
    });
    const desc = fn.description ? ` — ${fn.description}` : '';
    return `- ${fn.name}${desc}. Arguments: {${fields.join(', ')}}`;
  });
  return [
    'On-device tool calling: you do not have native function calling here. Instead, if and only if a tool condition has clearly and fully happened on this turn, add a "tool_calls" array to your JSON response object alongside "line", "options", "mood" and "gesture":',
    '{"line": "<what you say>", "options": ["<reply>", "<reply>", "<reply>"], "mood": "<mood>", "tool_calls": [{"name": "fire_trigger", "arguments": {"trigger": "<id>"}}]}',
    'If no tool applies, omit "tool_calls" or set it to []. Available tools:',
    ...descriptions,
  ].join('\n');
}

/** Returns a new message array with `toolsToPromptInstructions(tools)` appended to the system message. */
export function augmentMessagesWithTools(
  messages: readonly ChatMessage[],
  tools: readonly ToolDefinition[],
): ChatMessage[] {
  const instructions = toolsToPromptInstructions(tools);
  if (!instructions) return messages.map((m) => ({ ...m }));
  const result = messages.map((m) => ({ ...m }));
  const sysIndex = result.findIndex((m) => m.role === 'system');
  if (sysIndex >= 0) {
    const sys = result[sysIndex]!;
    result[sysIndex] = { ...sys, content: `${sys.content}\n\n${instructions}` };
  } else {
    result.unshift({ role: 'system', content: instructions });
  }
  return result;
}

export interface DeviceParseResult {
  /** Whether a JSON object was extracted and parsed cleanly from the raw model output. */
  jsonParsed: boolean;
  /** Human-readable parse error when `jsonParsed` is false. */
  parseError: string | null;
  /** JSON text (unwrapped from code fences when present) to send to POST /dialogue/evaluate. */
  textForEvaluate: string;
  /** Tool calls extracted from the model's JSON output. */
  toolCalls: RawToolCall[];
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/**
 * The JSON object in a small model's output, as written or mended: in a code fence or not, after
 * any preamble ("Character: ..."), and, when the model ran out of tokens mid-object, closed off
 * (an open string, array or object), with trailing commas dropped.
 */
function extractJsonObject(rawText: string): string | null {
  const fenced = /```(?:json)?\s*([\s\S]*?)(?:```|$)/i.exec(rawText);
  const candidate = fenced?.[1]?.trim() ?? rawText;
  const start = candidate.indexOf('{');
  if (start === -1) return null;
  const end = candidate.lastIndexOf('}');
  const whole = end > start ? candidate.slice(start, end + 1) : null;
  if (whole !== null && parses(whole)) return whole;
  const mended = mendJson(candidate.slice(start));
  if (parses(mended)) return mended;
  // Cut off in a key: drop the last unfinished entry instead.
  const shorter = mendJson(candidate.slice(start), true);
  if (parses(shorter)) return shorter;
  return whole ?? mended;
}

function parses(text: string): boolean {
  try {
    JSON.parse(text);
    return true;
  } catch {
    return false;
  }
}

/** Closes what a cut-off JSON object left open, and drops trailing commas. */
export function mendJson(text: string, dropLast = false): string {
  const closers: string[] = [];
  let inString = false;
  let escaped = false;
  let out = '';
  for (const ch of text) {
    out += ch;
    if (inString) {
      if (escaped) escaped = false;
      else if (ch === '\\') escaped = true;
      else if (ch === '"') inString = false;
      continue;
    }
    if (ch === '"') inString = true;
    else if (ch === '{') closers.push('}');
    else if (ch === '[') closers.push(']');
    else if (ch === '}' || ch === ']') {
      closers.pop();
      if (closers.length === 0) break;
    }
  }
  if (inString) out += escaped ? '\\"' : '"';
  // A key with no value yet, or a dangling comma or colon, goes before closing.
  out = out.replace(/,\s*"[^"]*"\s*:\s*$/, '').replace(/[,:]\s*$/, '');
  if (dropLast) out = out.replace(/,\s*"[^"]*"\s*$/, '');
  out += closers.reverse().join('');
  return out.replace(/,\s*([}\]])/g, '$1');
}

/**
 * A small model's answer in the shape the server expects: `line` (or reply/response/text/say),
 * `options` as three strings (from strings, `{text}` objects, or one string a line each), keys in
 * any case. Anything else it wrote (mood, gesture, tool calls) stays.
 */
function normalizeAnswer(parsed: Record<string, unknown>): Record<string, unknown> {
  const lower: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(parsed)) lower[key.toLowerCase()] = value;
  const line = ['line', 'reply', 'response', 'text', 'say', 'dialogue'].map((k) => lower[k]).find((v) => typeof v === 'string');
  let options = lower.options ?? lower.replies ?? lower.choices;
  if (typeof options === 'string') options = options.split(/\n+/).map((o) => o.replace(/^\s*(?:\d+[.)]|[-*•])\s*/, '').trim()).filter(Boolean);
  if (Array.isArray(options)) {
    options = options
      .map((o) => {
        if (typeof o === 'string') return o;
        if (isRecord(o)) {
          const text = o.text ?? o.reply ?? o.option;
          if (typeof text !== 'string') return undefined;
          if (o.kind !== undefined || o.item !== undefined || o.trigger !== undefined) {
            return { ...o, text };
          }
          return text;
        }
        return undefined;
      })
      .filter((o) => o !== undefined);
  }
  return {
    ...lower,
    ...(typeof line === 'string' && { line }),
    ...(options !== undefined && { options }),
  };
}

function normalizeToolCall(entry: unknown): RawToolCall | null {
  if (!isRecord(entry)) return null;
  // Standard shape: { name: "fire_trigger", arguments: { trigger: "..." } }
  if (typeof entry.name === 'string') {
    const args = entry.arguments;
    if (typeof args === 'string' || isRecord(args)) {
      return { name: entry.name, arguments: args };
    }
    if (args === undefined) return { name: entry.name, arguments: {} };
  }
  // OpenAI nested shape: { function: { name: "fire_trigger", arguments: ... } }
  if (isRecord(entry.function) && typeof entry.function.name === 'string') {
    const args = entry.function.arguments;
    if (typeof args === 'string' || isRecord(args)) {
      return { name: entry.function.name, arguments: args };
    }
    if (args === undefined) return { name: entry.function.name, arguments: {} };
  }
  return null;
}

/**
 * Parses raw text produced by an on-device model: checks whether it contains a valid JSON object
 * and extracts any JSON-encoded tool calls (`tool_calls` array or shorthand `<toolName>` key).
 */
export function parseDeviceOutput(rawText: string, tools: readonly ToolDefinition[]): DeviceParseResult {
  const extracted = extractJsonObject(rawText);
  if (extracted === null) {
    return {
      jsonParsed: false,
      parseError: 'No JSON object found in model output',
      textForEvaluate: rawText,
      toolCalls: [],
    };
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(extracted);
  } catch (err) {
    return {
      jsonParsed: false,
      parseError: err instanceof Error ? err.message : 'Invalid JSON',
      textForEvaluate: rawText,
      toolCalls: [],
    };
  }
  if (!isRecord(parsed)) {
    return {
      jsonParsed: false,
      parseError: 'JSON root is not an object',
      textForEvaluate: rawText,
      toolCalls: [],
    };
  }
  const toolCalls: RawToolCall[] = [];
  if (Array.isArray(parsed.tool_calls)) {
    for (const entry of parsed.tool_calls) {
      const normalized = normalizeToolCall(entry);
      if (normalized) toolCalls.push(normalized);
    }
  }
  // Forgiving shorthand: e.g. { "fire_trigger": { "trigger": "serve-milk" } } or { "fire_trigger": "serve-milk" }
  for (const tool of tools) {
    const name = tool.function.name;
    const direct = parsed[name];
    if (isRecord(direct)) {
      toolCalls.push({ name, arguments: direct });
    } else if (typeof direct === 'string' && direct.trim()) {
      toolCalls.push({ name, arguments: { trigger: direct.trim() } });
    }
  }
  // Inline structured triggers array: e.g. { "triggers": [{ "id": "serve-milk", "instrument": "bass" }] }
  if (
    toolCalls.length === 0 &&
    Array.isArray(parsed.triggers) &&
    tools.some((t) => t.function.name === 'fire_trigger')
  ) {
    for (const entry of parsed.triggers) {
      if (typeof entry === 'string' && entry.trim()) {
        toolCalls.push({ name: 'fire_trigger', arguments: { trigger: entry.trim() } });
      } else if (isRecord(entry)) {
        const id = entry.id ?? entry.trigger;
        if (typeof id === 'string' && id.trim()) {
          const args: Record<string, unknown> = { trigger: id.trim() };
          if (typeof entry.instrument === 'string' && entry.instrument.trim()) {
            args.instrument = entry.instrument.trim();
          }
          toolCalls.push({ name: 'fire_trigger', arguments: args });
        }
      }
    }
  }
  return {
    jsonParsed: true,
    parseError: null,
    textForEvaluate: JSON.stringify(normalizeAnswer(parsed)),
    toolCalls,
  };
}
