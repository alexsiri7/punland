import { vi } from 'vitest';
import { playGame } from '../../../src/app/game';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import {
  type Content,
  type DialogueTurn,
  type GameState,
  type Rect,
  fromSave,
  newGame,
} from '../../../src/domain';
import type { DialogueBackend } from '../../../src/presentation/ui';
import { FakeRenderer } from '../fakes/renderer';

/**
 * FakeRenderer that gives every visible entity in any real content room a valid
 * screen rect so `playGame()` mounts clickable hotspot buttons for all rooms.
 */
export class AnyRoomRenderer extends FakeRenderer {
  override hotspotBounds(hotspot: string): Rect | null {
    const existing = super.hotspotBounds(hotspot);
    if (existing) return existing;
    if (!this.view) return null;
    const entity = this.view.entities.find((e) => e.hotspot === hotspot);
    if (!entity || !entity.visible) return null;
    return { x: 100, y: 100, width: 80, height: 80 };
  }
}

export interface SeedOptions {
  room: string;
  act?: string;
  goals?: string[];
  addedGoals?: string[];
  stats?: Record<string, number>;
  flags?: Record<string, boolean | string | number>;
  inventory?: { items: string[]; pickedUp?: string[] };
  visited?: string[];
  world?: string;
  known?: string[];
  fired?: string[];
  spent?: string[];
  band?: Record<string, string>;
  bandName?: string;
  week?: number;
  day?: number;
  actions?: number;
}

export interface TurnCall {
  character: string;
  reply: string | null;
  carrying: readonly string[];
  state?: unknown;
  showing?: string;
  fired?: string;
}

export type OnTurn = (call: TurnCall) => DialogueTurn | Promise<DialogueTurn> | null;

export interface HeadlessGame {
  content: Content;
  container: HTMLElement;
  renderer: AnyRoomRenderer;
  session: GameSession;
  saved: string[];
  turns: TurnCall[];
  /** Step frames until walking completes and flush microtasks. */
  settle: () => Promise<void>;
  /** Step frames until both walking and active cues complete. */
  finishCue: () => Promise<void>;
  /** Skip active speech/cue lines by pressing '.' until cue is off. */
  skipCue: () => Promise<void>;
  /** Click a hotspot button by hotspot id or aria-label substring/regex. */
  clickHotspot: (idOrLabel: string | RegExp) => Promise<void>;
  /** Open inventory, select an item by id or label, and activate a hotspot. */
  useItemOn: (itemLabel: string | RegExp, hotspotIdOrLabel: string | RegExp) => Promise<void>;
  /** Return the open conversation dialog element, if any. */
  conversation: () => HTMLElement | null;
  /** Click a conversation choice button by text or regex. */
  pickChoice: (label: string | RegExp) => Promise<void>;
  /** Pick a written-chat node choice matching `next` (or null for Leave) from `conversationId`. */
  pickNode: (conversationId: string, next: string | null, nodeId?: string) => Promise<void>;
  /** Pick a sequence of written-chat nodes. */
  pickNodes: (conversationId: string, nexts: readonly string[]) => Promise<void>;
  /** Type a reply into the conversation textbox and submit it. */
  typeReply: (text: string) => Promise<void>;
  /** Clean up DOM and timers. */
  destroy: () => void;
}

let cachedContent: Content | null = null;
export function gameContent(): Content {
  if (!cachedContent) cachedContent = loadContent();
  return cachedContent;
}

export function seedState(content: Content, seed?: SeedOptions): GameState {
  if (!seed) return newGame(content);
  const save = {
    version: 1 as const,
    room: seed.room,
    savedAt: new Date().toISOString(),
    act: seed.act ?? '1',
    goals: seed.goals ?? [],
    addedGoals: seed.addedGoals ?? [],
    stats: seed.stats ?? Object.fromEntries(content.stats.map((s) => [s.id, s.start])),
    flags: seed.flags ?? {},
    inventory: {
      items: seed.inventory?.items ?? [...content.start.items],
      pickedUp: seed.inventory?.pickedUp ?? [],
    },
    visited: seed.visited ?? [seed.room],
    ...(seed.world ? { world: seed.world } : {}),
    ...(seed.known ? { known: seed.known } : {}),
    ...(seed.fired ? { fired: seed.fired } : {}),
    ...(seed.spent ? { spent: seed.spent } : {}),
    ...(seed.band ? { band: seed.band } : {}),
    ...(seed.bandName ? { bandName: seed.bandName } : {}),
    ...(seed.week !== undefined ? { week: seed.week } : {}),
    ...(seed.day !== undefined ? { day: seed.day } : {}),
    ...(seed.actions !== undefined ? { actions: seed.actions } : {}),
  };
  return fromSave(save as never, content);
}

/**
 * Mounts the full real `playGame()` UI + `GameSession` + real `loadContent()`
 * against `AnyRoomRenderer` in jsdom with fake timers.
 */
export async function startHeadlessGame(options: {
  content?: Content;
  seed?: SeedOptions;
  onTurn?: OnTurn;
  offline?: boolean;
} = {}): Promise<HeadlessGame> {
  vi.useFakeTimers();
  const content = options.content ?? gameContent();
  const container = document.createElement('div');
  container.id = 'game';
  document.body.append(container);

  const renderer = new AnyRoomRenderer();
  const saved: string[] = [];
  const state = seedState(content, options.seed);
  const session = new GameSession(content, state, {
    save: async (s) => {
      saved.push(JSON.stringify(s));
    },
  });

  const turns: TurnCall[] = [];
  const dialogue: DialogueBackend = {
    turn: async (character, reply, carrying, facts, showing, fired) => {
      const call: TurnCall = {
        character,
        reply,
        carrying,
        ...(facts !== undefined ? { state: facts } : {}),
        ...(showing !== undefined ? { showing } : {}),
        ...(fired !== undefined ? { fired } : {}),
      };
      turns.push(call);
      if (options.onTurn) return options.onTurn(call);
      return { line: '', options: [], ended: true, reason: 'offline' };
    },
  };

  const characterAi =
    options.offline !== undefined
      ? {
          get: () => (options.offline ? ('offline' as const) : ('server' as const)),
          set: () => {},
          choices: () => [{ id: 'offline' as const, label: 'Offline' }, { id: 'server' as const, label: 'Server' }],
        }
      : undefined;

  await playGame(container, session, renderer, dialogue, {}, undefined, characterAi as never);
  await vi.advanceTimersByTimeAsync(0);

  const settle = async () => {
    for (let i = 0; i < 400 && session.state.walk; i++) {
      renderer.step(100);
      await vi.advanceTimersByTimeAsync(0);
    }
    await vi.advanceTimersByTimeAsync(0);
  };

  const finishCue = async () => {
    for (let i = 0; i < 600 && (session.state.walk !== null || session.state.cue !== null); i++) {
      renderer.step(200);
      await vi.advanceTimersByTimeAsync(0);
    }
    await vi.advanceTimersByTimeAsync(0);
  };

  const skipCue = async () => {
    await settle();
    for (let i = 0; i < 120 && (session.state.cue !== null || session.state.walk !== null); i++) {
      if (session.state.walk) {
        renderer.step(100);
      } else {
        document.dispatchEvent(new KeyboardEvent('keydown', { key: '.', bubbles: true }));
        await vi.advanceTimersByTimeAsync(50);
      }
      await vi.advanceTimersByTimeAsync(0);
    }
    await vi.advanceTimersByTimeAsync(0);
  };

  const findHotspotButton = (idOrLabel: string | RegExp): HTMLButtonElement => {
    const buttons = [...container.querySelectorAll<HTMLButtonElement>('[aria-label="Hotspots"] button')];
    const match = buttons.find((btn) => {
      if (typeof idOrLabel === 'string') {
        return btn.dataset.hotspot === idOrLabel || btn.getAttribute('aria-label') === idOrLabel;
      }
      return idOrLabel.test(btn.getAttribute('aria-label') ?? '') || idOrLabel.test(btn.dataset.hotspot ?? '');
    });
    if (!match) {
      const avail = buttons.map((b) => `${b.dataset.hotspot}(${b.getAttribute('aria-label')})`).join(', ');
      throw new Error(`Hotspot ${String(idOrLabel)} not found in room "${session.state.room}". Available: ${avail}`);
    }
    return match;
  };

  const clickHotspot = async (idOrLabel: string | RegExp) => {
    findHotspotButton(idOrLabel).click();
    await settle();
  };

  const useItemOn = async (itemIdOrLabel: string | RegExp, hotspotIdOrLabel: string | RegExp) => {
    const bagToggle = container.querySelector<HTMLButtonElement>('button[aria-label^="Inventory"], button[aria-label^="Bag"]');
    if (bagToggle && bagToggle.getAttribute('aria-expanded') === 'false') {
      bagToggle.click();
      await vi.advanceTimersByTimeAsync(0);
    }
    const itemName = typeof itemIdOrLabel === 'string' && content.items[itemIdOrLabel] ? content.items[itemIdOrLabel]!.name : null;
    const items = [...container.querySelectorAll<HTMLButtonElement>('[aria-label="Inventory"] button, .inventory button')];
    const itemBtn =
      (itemName && items.find((b) => b.getAttribute('aria-label') === `Use ${itemName} on…`)) ||
      (itemName && items.find((b) => b.getAttribute('aria-label') === itemName)) ||
      items.find((btn) => {
        const text = btn.getAttribute('aria-label') || btn.textContent || '';
        return typeof itemIdOrLabel === 'string' ? text === itemIdOrLabel : itemIdOrLabel.test(text);
      });
    if (!itemBtn) {
      const avail = items.map((b) => `(${b.getAttribute('aria-label') ?? b.textContent})`).join(', ');
      throw new Error(`Inventory item ${String(itemIdOrLabel)} not found. Available: ${avail}`);
    }
    itemBtn.click();
    await vi.advanceTimersByTimeAsync(0);
    await clickHotspot(hotspotIdOrLabel);
  };

  const conversation = (): HTMLElement | null => {
    const el = container.querySelector<HTMLElement>('[role="dialog"].dialogue, .dialogue[role="dialog"], [role="region"][aria-label]');
    const dialogs = [...container.querySelectorAll<HTMLElement>('[role="dialog"], [role="region"]')].filter(
      (d) => !d.hidden && d.classList.contains('dialogue'),
    );
    return dialogs[0] ?? (el && !el.hidden ? el : null);
  };

  const pickChoice = async (label: string | RegExp) => {
    const panel = conversation();
    if (!panel) throw new Error('No open conversation panel');
    const buttons = [...panel.querySelectorAll<HTMLButtonElement>('button')].filter((b) => !b.hidden && !b.disabled);
    const btn = buttons.find((b) => {
      const text = b.getAttribute('aria-label') || b.textContent || '';
      return typeof label === 'string' ? text.includes(label) : label.test(text);
    });
    if (!btn) {
      const avail = buttons.map((b) => b.textContent?.trim()).join(' | ');
      throw new Error(`Choice ${String(label)} not found. Available: ${avail}`);
    }
    btn.click();
    await vi.advanceTimersByTimeAsync(0);
    await finishCue();
  };

  const pickNode = async (conversationId: string, next: string | null, nodeId?: string) => {
    const conv = content.conversations?.[conversationId];
    if (!conv) throw new Error(`Conversation "${conversationId}" not found`);
    const nodes = Object.values(conv.nodes).filter(
      (n) => n.type === 'choice' && (nodeId === undefined || n.id === nodeId),
    );
    const option = nodes
      .flatMap((n) => (n.type === 'choice' ? n.options : []))
      .find((o) => (o.next ?? null) === next);
    if (!option) throw new Error(`Choice to ${String(next)} not found in ${conversationId}`);
    await pickChoice(option.text);
  };

  const pickNodes = async (conversationId: string, nexts: readonly string[]) => {
    for (const next of nexts) await pickNode(conversationId, next);
  };

  const typeReply = async (text: string) => {
    const panel = conversation();
    if (!panel) throw new Error('No open conversation panel');
    const input = panel.querySelector<HTMLInputElement>('input[type="text"], input:not([type]), textarea');
    if (!input) throw new Error('No reply textbox in conversation panel');
    input.value = text;
    input.dispatchEvent(new Event('input', { bubbles: true }));
    const form = input.closest('form');
    if (form) {
      form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    } else {
      input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    }
    await vi.advanceTimersByTimeAsync(50);
    await settle();
  };

  return {
    content,
    container,
    renderer,
    session,
    saved,
    turns,
    settle,
    finishCue,
    skipCue,
    clickHotspot,
    useItemOn,
    conversation,
    pickChoice,
    pickNode,
    pickNodes,
    typeReply,
    destroy: () => {
      renderer.destroy();
      container.remove();
      vi.useRealTimers();
    },
  };
}
